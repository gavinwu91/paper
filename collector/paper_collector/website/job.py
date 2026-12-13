"""enrich-website：对有官网的线索抓首页和联系页，补充公开联系方式。

合规：先读 robots.txt，同域名每 2 秒最多 1 个请求，超时 10 秒；
遇到 403/429、验证码或登录页就记录并跳过，不尝试绕过。
"""
from __future__ import annotations

import logging
import time
from urllib import robotparser
from urllib.parse import urlparse

import requests

from ..config import Settings
from ..store.lead_store import LeadStore, RawLead
from .extractor import contact_page_links, extract_contacts, looks_blocked, normalize_site_url

log = logging.getLogger(__name__)

DOMAIN_INTERVAL = 2.0
TIMEOUT = 10
RETRY_BACKOFF = (5, 15)   # 超时或连接失败时的重试等待（秒），之后放弃
# 不抓取的平台（PLAN 11），官网字段若指向这些域名直接跳过
BLOCKED_DOMAINS = ("dianping.com", "meituan.com", "ctrip.com", "trip.com", "douyin.com",
                   "qunar.com", "fliggy.com", "elong.com")


class Blocked(Exception):
    pass


class PoliteFetcher:
    """robots 检查 + 限速。per_host=False 时所有请求共用一个间隔（同一网站多个子域名时用）。"""

    def __init__(self, user_agent: str, interval: float = DOMAIN_INTERVAL, per_host: bool = True):
        self.interval = interval
        self.per_host = per_host
        self.http = requests.Session()
        self.http.headers["User-Agent"] = user_agent
        self.user_agent = user_agent
        self._last: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}

    def _wait(self, host: str) -> None:
        host = host if self.per_host else "*"
        wait = self.interval - (time.monotonic() - self._last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self._last[host] = time.monotonic()

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        root = f"{p.scheme}://{p.netloc}"
        if root not in self._robots:
            self._wait(p.netloc)
            rp = robotparser.RobotFileParser()
            try:
                r = self.http.get(root + "/robots.txt", timeout=TIMEOUT)
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                elif r.status_code >= 400:
                    rp.allow_all = True
                else:
                    rp.parse(r.text.splitlines())
            except requests.RequestException:
                rp.allow_all = True     # robots 取不到按允许处理，正文请求仍会限速
            self._robots[root] = rp
        return self._robots[root].can_fetch(self.user_agent, url)

    def get(self, url: str, params: dict | None = None) -> tuple[str, str]:
        """返回 (最终 URL, HTML)。"""
        if not self.allowed(url):
            raise Blocked(f"robots.txt 禁止: {url}")
        for attempt, backoff in enumerate(RETRY_BACKOFF + (None,)):
            self._wait(urlparse(url).netloc)
            try:
                r = self.http.get(url, params=params, timeout=TIMEOUT)
                break
            except (requests.Timeout, requests.ConnectionError):
                if backoff is None:
                    raise
                log.info("请求超时或连接失败，%s 秒后重试：%s", backoff, url)
                time.sleep(backoff)
        if r.status_code in (401, 403, 429):
            raise Blocked(f"HTTP {r.status_code}: {url}")
        r.raise_for_status()
        if "html" not in r.headers.get("Content-Type", "html"):
            raise Blocked(f"不是网页: {url}")
        r.encoding = r.apparent_encoding if r.encoding in (None, "ISO-8859-1") else r.encoding
        if looks_blocked(r.text):
            raise Blocked(f"疑似验证码或登录页: {url}")
        return r.url, r.text


def _pending_leads(conn, limit: int, force: bool) -> list[dict]:
    sql = ("SELECT l.id, l.name, l.category, l.website FROM sales_lead l"
           " WHERE l.website IS NOT NULL AND l.website <> '' AND l.status <> '勿扰'")
    if not force:
        sql += (" AND NOT EXISTS (SELECT 1 FROM lead_source s WHERE s.lead_id=l.id"
                " AND s.source='website')")
    sql += " ORDER BY l.score DESC, l.id LIMIT %s"
    with conn.cursor() as cur:
        cur.execute(sql, (limit,))
        return cur.fetchall()


def enrich(conn, s: Settings, limit: int, force: bool) -> dict:
    fetcher = PoliteFetcher(s.user_agent)
    store = LeadStore(conn)
    stats = {"leads": 0, "pages": 0, "contacts": 0, "skipped": 0}
    for lead in _pending_leads(conn, limit, force):
        stats["leads"] += 1
        home = normalize_site_url(lead["website"])
        result = {"pages": [], "error": None}
        contacts = []
        if not home or any(d in urlparse(home).netloc for d in BLOCKED_DOMAINS):
            result["error"] = "官网地址无效或属于禁止抓取的平台"
        else:
            try:
                final_url, html = fetcher.get(home)
                result["pages"].append(final_url)
                contacts += extract_contacts(html, final_url)
                for link in contact_page_links(html, final_url):
                    try:
                        url, sub = fetcher.get(link)
                    except (Blocked, requests.RequestException) as e:
                        log.info("跳过子页面 %s：%s", link, e)
                        continue
                    result["pages"].append(url)
                    contacts += extract_contacts(sub, url)
            except (Blocked, requests.RequestException) as e:
                result["error"] = str(e)[:300]
        if result["error"]:
            stats["skipped"] += 1
            log.info("线索 %s %s：%s", lead["id"], lead["name"], result["error"])
        stats["pages"] += len(result["pages"])
        # 记录一条 website 来源（无论成功与否），下次默认不再重复抓
        marker = RawLead(source="website", source_ref=str(lead["id"]), url=home, raw=result,
                         name=lead["name"], category=lead["category"])
        store.save_source(lead["id"], marker)
        added = store.add_contacts(lead["id"], contacts)
        stats["contacts"] += added
        store.rescore([lead["id"]])
        conn.commit()
    return stats
