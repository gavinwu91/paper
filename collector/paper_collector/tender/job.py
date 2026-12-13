"""tender：按关键词检索中国政府采购网，写入 tender_notice，采购单位并入线索池。

- 默认只保留北京的公告（--all-regions 关闭过滤）
- 请求间隔 ≥ 3 秒（所有子域名共用），遇到验证码、403、429 立即停止，改为手动处理
- 增量：一页里全是已入库的公告，就不再往后翻
- 中标、成交、合同公告识别出合同到期日的，提前 60 天生成 crm_task（类型"招标"）
"""
from __future__ import annotations

import datetime as dt
import logging

import requests

from ..config import Settings
from ..pipeline.normalizer import detect_district, split_phones
from ..store.lead_store import Contact, LeadStore, RawLead
from ..website.job import Blocked, PoliteFetcher
from . import ccgp

log = logging.getLogger(__name__)

REQUEST_INTERVAL = 3.0
REMIND_DAYS_BEFORE = 60


def is_beijing(item: ccgp.NoticeItem) -> bool:
    return (item.region or "").startswith("北京") or "北京" in (item.buyer or "")


def _existing(conn, url: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute("SELECT id, lead_id FROM tender_notice WHERE url=%s", (url,))
        return cur.fetchone()


def _save_notice(conn, item: ccgp.NoticeItem, d: ccgp.NoticeDetail, buyer: str | None) -> int:
    keywords = ",".join(ccgp.matched_keywords(item.title + item.summary))
    values = {
        "source": "ccgp",
        "url": item.url[:500],
        "title": item.title[:300],
        "notice_type": item.notice_type,
        "buyer": (buyer or "")[:160] or None,
        "buyer_district": detect_district(None, (buyer or "") + (d.buyer_address or "")),
        "agency": (item.agency or "")[:160] or None,
        "winner": ",".join(d.winners)[:160] or None,
        "budget": d.budget,
        "amount": d.amount,
        "keywords": keywords[:200] or None,
        "publish_date": item.publish_date,
        "deadline": d.deadline,
        "contract_end_date": d.contract_end_date,
    }
    cols = ", ".join(values)
    updates = ", ".join(f"{k}=VALUES({k})" for k in values if k not in ("source", "url"))
    with conn.cursor() as cur:
        cur.execute(f"INSERT INTO tender_notice ({cols}) VALUES ({', '.join(['%s'] * len(values))})"
                    f" ON DUPLICATE KEY UPDATE {updates}, fetched_at=CURRENT_TIMESTAMP",
                    list(values.values()))
        cur.execute("SELECT id FROM tender_notice WHERE url=%s", (values["url"],))
        return cur.fetchone()["id"]


def _link_lead(conn, item: ccgp.NoticeItem, d: ccgp.NoticeDetail, buyer: str) -> int:
    """采购单位并入线索池：只取采购单位的公开电话，不保存联系人姓名。"""
    contacts = [Contact(p.kind, p.value, "采购", p.is_personal, item.url)
                for p in split_phones(d.buyer_contact)]
    lead = RawLead(
        source="ccgp",
        source_ref=ccgp.notice_ref(item.url),
        url=item.url,
        raw={"title": item.title, "notice_type": item.notice_type, "buyer": buyer,
             "buyer_address": d.buyer_address, "region": d.region or item.region,
             "publish_date": item.publish_date.isoformat(), "pinmu": item.pinmu},
        name=buyer,
        category=ccgp.classify_buyer(buyer),
        sub_category="政府采购单位",
        district=detect_district(None, buyer + (d.buyer_address or "")),
        address=d.buyer_address,
        contacts=contacts,
    )
    store = LeadStore(conn)
    lead_id, _ = store.upsert(lead)
    return lead_id


def _first_admin(conn) -> int | None:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM sys_user WHERE enabled AND role='ADMIN' ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row["id"] if row else None


def _remind(conn, tender_id: int, lead_id: int | None, item: ccgp.NoticeItem,
            end: dt.date, owner_id: int) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM crm_task WHERE tender_id=%s", (tender_id,))
        if cur.fetchone():
            return False
        due = max(end - dt.timedelta(days=REMIND_DAYS_BEFORE), dt.date.today())
        cur.execute(
            "INSERT INTO crm_task (owner_id, type, title, lead_id, tender_id, due_date, note)"
            " VALUES (%s, '招标', %s, %s, %s, %s, %s)",
            (owner_id, f"合同 {end.isoformat()} 到期，提前联系：{item.title}"[:200], lead_id,
             tender_id, due, item.url[:1000]))
    return True


def run(conn, s: Settings, keywords: list[str], time_type: int, max_pages: int,
        all_regions: bool, force: bool) -> dict:
    fetcher = PoliteFetcher(s.user_agent, interval=REQUEST_INTERVAL, per_host=False)
    owner_id = _first_admin(conn)
    if owner_id is None:
        log.warning("sys_user 里没有启用的 ADMIN 账号，本次不生成招标提醒任务")
    stats = {"pages": 0, "notices": 0, "saved": 0, "leads": 0, "tasks": 0, "skipped_region": 0}
    stats["failed_keywords"] = []
    try:
        for kw in keywords:
            try:
                _run_keyword(conn, fetcher, kw, time_type, max_pages, all_regions, force,
                             owner_id, stats)
            except requests.RequestException as e:
                conn.rollback()
                log.error("关键词 %s 网络错误，跳过，下次再跑：%s", kw, e)
                stats["failed_keywords"].append(kw)
    except Blocked as e:
        conn.rollback()
        log.error("被拦截，立即停止（不要尝试绕过，改为手动导入）：%s", e)
        stats["stopped"] = str(e)
    return stats


def _run_keyword(conn, fetcher, kw, time_type, max_pages, all_regions, force, owner_id,
                 stats) -> None:
    page, pages = 1, 1
    while page <= min(pages, max_pages):
        _, html = fetcher.get(ccgp.SEARCH_URL, ccgp.search_params(kw, page, time_type))
        items, pages = ccgp.parse_search(html)
        stats["pages"] += 1
        log.info("%s 第 %s/%s 页：%s 条", kw, page, pages, len(items))
        relevant = known = 0
        for item in items:
            stats["notices"] += 1
            if not all_regions and not is_beijing(item):
                stats["skipped_region"] += 1
                continue
            relevant += 1
            old = _existing(conn, item.url)
            if old and not force:
                known += 1
                continue
            _, detail_html = fetcher.get(item.url)
            d = ccgp.parse_detail(detail_html, item.publish_date)
            buyer = d.buyer or item.buyer
            tender_id = _save_notice(conn, item, d, buyer)
            lead_id = old["lead_id"] if old else None
            if buyer:
                lead_id = _link_lead(conn, item, d, buyer)
                with conn.cursor() as cur:
                    cur.execute("UPDATE tender_notice SET lead_id=%s WHERE id=%s",
                                (lead_id, tender_id))
                LeadStore(conn).rescore([lead_id])
                stats["leads"] += 1
            if (owner_id and d.contract_end_date and item.notice_type in ccgp.AWARD_TYPES
                    and d.contract_end_date >= dt.date.today()):
                stats["tasks"] += _remind(conn, tender_id, lead_id, item,
                                          d.contract_end_date, owner_id)
            conn.commit()
            stats["saved"] += 1
        if relevant and known == relevant and not force:
            break   # 这一页的北京公告都已入库，后面更旧，不再翻
        page += 1
