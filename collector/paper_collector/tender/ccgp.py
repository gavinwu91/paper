"""中国政府采购网（ccgp.gov.cn）搜索结果和公告详情解析。纯函数，不访问网络。

页面结构按 2026-12 实际页面编写：
- 搜索结果 ul.vT-srch-result-list-bid > li，每条有标题链接、摘要 p、span（时间 | 采购人 | 代理机构 | 公告类型 | 地区 | 品目）
- 页数在 Pager({size: N, ...}) 里
- 详情页 div.table 是公告概要表（采购单位、地址、联系方式、行政区域、预算或中标金额），
  div.vF_detail_content 是正文
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import Decimal

from bs4 import BeautifulSoup

from ..pipeline.normalizer import to_halfwidth

SEARCH_URL = "http://search.ccgp.gov.cn/bxsearch"
KEYWORDS = ("卫生纸", "卷纸", "大盘纸", "擦手纸", "抽纸", "餐巾纸", "纸巾", "生活用纸",
            "保洁用品", "清洁用品")
# 时间范围：0 今日 / 1 近3日 / 2 近1周 / 3 近1月 / 4 近3月 / 5 近半年
TIME_TYPES = {0, 1, 2, 3, 4, 5}

PURCHASE_TYPES = ("公开招标", "询价", "竞争性谈判", "竞争性磋商", "单一来源", "邀请", "资格预审", "采购公告")
AWARD_TYPES = ("中标公告", "成交公告", "合同公告")


@dataclass
class NoticeItem:
    url: str
    title: str
    summary: str
    publish_date: dt.date
    buyer: str | None
    agency: str | None
    notice_type: str
    region: str | None
    pinmu: str | None


@dataclass
class NoticeDetail:
    buyer: str | None = None
    buyer_address: str | None = None
    buyer_contact: str | None = None
    region: str | None = None
    budget: Decimal | None = None
    amount: Decimal | None = None
    winners: list[str] = field(default_factory=list)
    deadline: dt.datetime | None = None
    contract_end_date: dt.date | None = None


def search_params(keyword: str, page: int, time_type: int) -> dict:
    return {"searchtype": 1, "page_index": page, "bidSort": 0, "pinMu": 0, "bidType": 0,
            "dbselect": "bidx", "kw": keyword, "timeType": time_type}


def notice_ref(url: str) -> str:
    """公告编号，如 t20261210_27852562。"""
    m = re.search(r"/(t\d{8}_\d+)\.s?htm", url)
    return m.group(1) if m else url[-100:]


def normalize_notice_type(text: str) -> str:
    t = (text or "").strip()
    if "中标" in t:
        return "中标公告"
    if "成交" in t:
        return "成交公告"
    if "合同" in t:
        return "合同公告"
    if "更正" in t:
        return "更正公告"
    if any(w in t for w in PURCHASE_TYPES):
        return "采购公告"
    return (t or "其他公告")[:20]


def parse_search(html: str) -> tuple[list[NoticeItem], int]:
    """返回 (本页公告, 总页数)。"""
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for li in soup.select("ul.vT-srch-result-list-bid > li"):
        a = li.find("a", href=True)
        span = li.find("span")
        if not a or not span:
            continue
        strongs = [s.get_text(" ", strip=True) for s in span.find_all("strong")]
        parts = [p.strip() for p in span.get_text("|", strip=True).split("|")]
        parts = [p for p in parts if p]
        date_m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", parts[0] if parts else "")
        if not date_m:
            continue

        def after(prefix: str) -> str | None:
            for p in parts:
                if p.startswith(prefix):
                    return p[len(prefix):].strip() or None
            return None

        notice_type = strongs[0] if strongs else ""
        # 地区紧跟在公告类型后面
        region = None
        if notice_type in parts:
            i = parts.index(notice_type)
            if i + 1 < len(parts) and parts[i + 1] not in strongs:
                region = parts[i + 1]
        p = li.find("p")
        items.append(NoticeItem(
            url=a["href"].strip(),
            title=to_halfwidth(a.get_text("", strip=True)),
            summary=to_halfwidth(p.get_text(" ", strip=True)) if p else "",
            publish_date=dt.date(*map(int, date_m.groups())),
            buyer=after("采购人："),
            agency=after("代理机构："),
            notice_type=normalize_notice_type(notice_type),
            region=region,
            pinmu=strongs[1] if len(strongs) > 1 and strongs[1] else None,
        ))
    m = re.search(r"Pager\(\{\s*size:\s*(\d+)", html)
    pages = int(m.group(1)) if m else (1 if items else 0)
    return items, pages


def parse_money(text: str | None) -> Decimal | None:
    """"190.787 万元" / "￥1,234.50元" → 元。"""
    if not text:
        return None
    t = to_halfwidth(text).replace(",", "").replace("￥", "").replace("¥", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(万)?\s*元", t)
    if not m:
        return None
    value = Decimal(m.group(1)) * (10000 if m.group(2) else 1)
    return value.quantize(Decimal("0.01")) if value > 0 else None   # 0 元表示公告没填，按未知处理


def _table_pairs(table) -> dict[str, str]:
    """概要表是 td 标签和值交替排列，取成 {标签: 值}。"""
    cells = [td.get_text(" ", strip=True) for td in table.find_all("td")]
    pairs = {}
    for i in range(0, len(cells) - 1):
        key = cells[i].rstrip("：:")
        if key and key not in pairs and len(key) <= 12:
            pairs[key] = cells[i + 1]
    return pairs


_DATE = r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"


def parse_contract_end(text: str, publish_date: dt.date) -> dt.date | None:
    """合同履行期限 / 服务期限 → 到期日。识别不了返回 None，交给人工。"""
    m = re.search(r"(合同履行期限|服务期限|履约期限|合同期限|供货期限|服务期)[^。\n]{0,80}", text)
    if not m:
        return None
    seg = m.group(0)
    dates = re.findall(_DATE, seg)
    if dates:
        try:
            return dt.date(*map(int, dates[-1]))
        except ValueError:
            return None
    y = re.search(r"(\d{4})\s*年度", seg)
    if y:
        return dt.date(int(y.group(1)), 12, 31)
    n = re.search(r"(\d+)\s*(个月|年)", seg)
    if n and "签订" in seg:
        months = int(n.group(1)) * (12 if n.group(2) == "年" else 1)
        y, mth = divmod(publish_date.month - 1 + months, 12)
        return dt.date(publish_date.year + y, mth + 1, min(publish_date.day, 28))
    return None


def parse_deadline(text: str) -> dt.datetime | None:
    m = re.search(_DATE + r"\s*(\d{1,2})\s*[点时:：]\s*(\d{1,2})?\s*分?[^。]{0,20}?前\s*(提交|递交)", text)
    if not m:
        return None
    y, mo, d, h, mi = (int(x) if x else 0 for x in m.groups()[:5])
    try:
        return dt.datetime(y, mo, d, h, mi)
    except ValueError:
        return None


def parse_detail(html: str, publish_date: dt.date) -> NoticeDetail:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    d = NoticeDetail()
    table = soup.select_one("div.table")
    pairs = _table_pairs(table) if table else {}
    d.buyer = pairs.get("采购单位") or None
    d.buyer_address = pairs.get("采购单位地址") or None
    d.buyer_contact = pairs.get("采购单位联系方式") or None
    d.region = pairs.get("行政区域") or None
    d.budget = parse_money(pairs.get("预算金额"))
    d.amount = parse_money(pairs.get("总中标金额") or pairs.get("总成交金额"))

    content = soup.select_one("div.vF_detail_content")
    text = to_halfwidth(content.get_text("\n", strip=True)) if content else ""
    if d.budget is None:
        m = re.search(r"预算金额[:：]\s*([^\n]{1,40})", text)
        d.budget = parse_money(m.group(1)) if m else None
    if d.amount is None:
        m = re.search(r"总中标成交金额[:：]\s*([^\n]{1,40})", text)
        d.amount = parse_money(m.group(1)) if m else None
    seen = []
    for w in re.findall(r"中标成交供应商名称[:：]\s*([^\n]{2,80})", text):
        if w not in seen:
            seen.append(w.strip())
    d.winners = seen
    d.deadline = parse_deadline(text)
    d.contract_end_date = parse_contract_end(text, publish_date)
    return d


def matched_keywords(text: str, keywords=KEYWORDS) -> list[str]:
    return [k for k in keywords if k in text]


def classify_buyer(name: str) -> str:
    """按采购单位名称猜类别，猜不出归为机关。"""
    if re.search(r"医院|卫生院|诊所|社区卫生服务|疾病预防|急救|妇幼|保健院", name):
        return "medical"
    if re.search(r"大学|学院|学校|中学|小学|幼儿园|职高|附中|附小|教育", name):
        return "school"
    if re.search(r"养老|敬老|福利院|老年|颐养|托老", name):
        return "eldercare"
    if re.search(r"酒店|宾馆|饭店|招待所|度假村", name):
        return "hotel"
    if re.search(r"物业", name):
        return "property"
    return "gov"
