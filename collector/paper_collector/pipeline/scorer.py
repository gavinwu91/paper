"""线索打分（PLAN 6.4），0～100，第一期按规则算。规则集中在这里，方便调整。"""
from __future__ import annotations

from dataclasses import dataclass

CATEGORY_SCORE = {
    "hotel": 40, "resort": 40,
    "property": 35, "cleaning": 35,
    "office": 30, "mall": 30,
    "restaurant": 25, "medical": 25, "school": 25, "eldercare": 25, "gov": 25,
    "leisure": 15,
}
HAS_LANDLINE = 10
HAS_WEBSITE = 5
HAS_BUSINESS_EMAIL = 10
CHAIN_3 = 10
CHAIN_10 = 10
PREMIUM = 10
IN_TENDER = 20
# 名称里出现才加分（"宾馆"只看名称，因为高德类型名"宾馆酒店"人人都有）
PREMIUM_NAME_WORDS = ("度假村", "国际", "大酒店", "宾馆", "饭店")
# 星级看类型和规模说明
PREMIUM_STAR_WORDS = ("四星", "五星", "豪华", "奢华")


@dataclass
class ScoreInput:
    category: str
    name: str = ""
    sub_category: str | None = None
    scale_note: str | None = None
    has_landline: bool = False
    has_website: bool = False
    has_business_email: bool = False
    chain_size: int | None = None
    in_tender: bool = False
    do_not_contact: bool = False


def score(x: ScoreInput) -> int:
    if x.do_not_contact:
        return 0
    total = CATEGORY_SCORE.get(x.category, 0)
    if x.has_landline:
        total += HAS_LANDLINE
    if x.has_website:
        total += HAS_WEBSITE
    if x.has_business_email:
        total += HAS_BUSINESS_EMAIL
    chain = x.chain_size or 0
    if chain >= 3:
        total += CHAIN_3
    if chain >= 10:
        total += CHAIN_10
    star_text = " ".join(filter(None, (x.sub_category, x.scale_note)))
    if any(w in (x.name or "") for w in PREMIUM_NAME_WORDS) \
            or any(w in star_text for w in PREMIUM_STAR_WORDS):
        total += PREMIUM
    if x.in_tender:
        total += IN_TENDER
    return min(total, 100)
