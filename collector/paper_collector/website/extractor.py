"""从官网 HTML 中提取公开联系方式。纯函数，不访问网络。"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ..pipeline.normalizer import clean_phone, is_personal_email, to_halfwidth
from ..store.lead_store import Contact

CONTACT_LINK_WORDS = ("联系", "联系我们", "contact", "关于", "about", "合作")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LANDLINE_RE = re.compile(r"(?<!\d)(?:0\d{2,3}[-\s]?\d{3,4}[-\s]?\d{4}|400[-\s]?\d{3}[-\s]?\d{4})(?!\d)")
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
# 匹配位置前面多少个字里找用途关键词
PURPOSE_WINDOW = 30
PURPOSE_WORDS = (
    ("采购", "采购"),
    ("商务合作", "商务合作"), ("合作", "商务合作"), ("招商", "商务合作"), ("商务", "商务合作"),
    ("总机", "总机"), ("前台", "前台"),
    ("客服", "客服"), ("服务热线", "客服"),
)
BLOCK_MARKERS = ("验证码", "captcha", "请登录", "安全验证", "人机验证")
_IGNORED_EMAIL_SUFFIX = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")


def page_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    mailtos = " ".join(a["href"][7:].split("?")[0] for a in soup.select('a[href^="mailto:"]'))
    return to_halfwidth(soup.get_text(" ", strip=True) + " " + mailtos)


def looks_blocked(html: str) -> bool:
    """可见内容里出现验证码、登录提示。先去掉注释和脚本，避免被注释掉的旧表单误判。"""
    visible = re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>", "", html,
                     flags=re.S | re.I)
    lower = visible[:30000].lower()
    return any(m in lower for m in BLOCK_MARKERS)


def guess_purpose(text: str, start: int) -> str:
    window = text[max(0, start - PURPOSE_WINDOW):start]
    best, best_pos = "未知", -1
    for word, purpose in PURPOSE_WORDS:
        pos = window.rfind(word)
        if pos > best_pos:      # 取离号码最近的关键词
            best, best_pos = purpose, pos
    return best


def extract_contacts(html: str, source_url: str) -> list[Contact]:
    text = page_text(html)
    found: dict[tuple[str, str], Contact] = {}

    def add(kind: str, value: str, start: int, personal: bool) -> None:
        key = (kind, value)
        purpose = guess_purpose(text, start)
        if key not in found or (found[key].purpose == "未知" and purpose != "未知"):
            found[key] = Contact(kind, value, purpose, personal, source_url)

    for m in EMAIL_RE.finditer(text):
        email = m.group(0).lower().rstrip(".")
        if not email.endswith(_IGNORED_EMAIL_SUFFIX):
            add("email", email, m.start(), is_personal_email(email))
    for m in LANDLINE_RE.finditer(text):
        add("phone", clean_phone(m.group(0)), m.start(), False)
    for m in MOBILE_RE.finditer(text):
        add("mobile", m.group(0), m.start(), True)   # 手机号视为疑似个人信息
    return list(found.values())


def contact_page_links(html: str, base_url: str, limit: int = 3) -> list[str]:
    """同域名下链接文字或地址含"联系/关于/合作"等的页面。"""
    soup = BeautifulSoup(html, "html.parser")
    host = urlparse(base_url).netloc
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        label = (a.get_text(" ", strip=True) + " " + a["href"]).lower()
        if not any(w in label for w in CONTACT_LINK_WORDS):
            continue
        url = urljoin(base_url, a["href"]).split("#")[0]
        if urlparse(url).scheme in ("http", "https") and urlparse(url).netloc == host \
                and url not in links and url.rstrip("/") != base_url.rstrip("/"):
            links.append(url)
        if len(links) >= limit:
            break
    return links


def normalize_site_url(website: str) -> str | None:
    w = (website or "").strip().split(";")[0].split("，")[0].split(",")[0].strip()
    if not w:
        return None
    if not re.match(r"^https?://", w, re.I):
        w = "http://" + w
    return w if urlparse(w).netloc else None
