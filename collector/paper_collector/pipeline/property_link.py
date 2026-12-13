"""物业公司 ↔ 写字楼关联。纯函数，不依赖数据库。

写字楼的纸品一般由物业公司采购，拿下一家物业公司就可能进入它管理的多栋楼。
高德数据里没有"谁管哪栋楼"，这里按三条规则推测，结果写入 lead_relation，人工可核实：

1. address：物业的地址里写着楼名（物业办公室就在楼里），可信度 0.9
2. name：物业的名称里含楼名，如"e世界财富中心物业"，可信度 0.85
3. nearby：两点距离 ≤ 80 米，可信度 0.5
前两条还要求两点距离 ≤ 1000 米，避免不同地方的同名楼误配。
"""
from __future__ import annotations

import re

from .normalizer import to_halfwidth

# 名称里有这些词才算物业公司或物业服务处
PROPERTY_WORDS = ("物业", "管理处", "服务中心", "客户服务", "管理中心")
# 名称里带"物业"但不是物业公司的：中介、快递柜、驿站、充电设施、广告等
NOT_PROPERTY = ("不动产", "中介", "房产", "地产经纪", "链家", "我爱我家", "麦田", "快递", "丰巢", "驿站",
                "换电", "充电", "广告", "租售", "售楼", "摄影", "律师", "维修", "家政", "社区服务站",
                "居民服务", "党群", "警务", "邮政", "二手房", "专营店", "租赁", "置业", "经纪", "朴邻")
# 常见物业品牌（名称中出现即归为该品牌）
KNOWN_BRANDS = ("万科", "中海", "首开", "首创", "保利", "碧桂园", "金茂", "绿城", "龙湖", "华润", "招商",
                "远洋", "金融街", "戴德梁行", "仲量联行", "世邦魏理仕", "第一太平", "高力", "中信", "方圆",
                "鑫远", "天鸿", "北辰", "中铁", "中建", "华贸", "国贸", "SOHO", "嘉里", "凯德", "富力",
                "雅居乐", "世茂", "融创", "旭辉", "新城", "金地", "建邦", "均豪", "长城", "开元")

# 住宅小区的物业：只认地址或名称证据，不按距离推测（旁边的写字楼通常不归它管）
RESIDENTIAL_WORDS = ("小区", "家园", "花园", "嘉园", "公寓", "社区", "存车", "别墅", "里", "村", "苑")

GENERIC_NAMES = ("物业", "物业服务中心", "物业管理中心", "物业管理处", "物业服务处", "服务中心", "客户服务中心", "管理处")

_BUILDING_SUFFIX = re.compile(r"(?:[A-Za-z0-9一二三四五六七八九十东南西北中]+[座栋幢]|\d+号楼|[东南西北主副]楼|写字楼|办公楼|塔楼|\d+期)$")
_BRACKETS = re.compile(r"[(\[【].*?[)\]】]")
MIN_NAME_LEN = 3


def is_property_company(name: str) -> bool:
    n = to_halfwidth(name or "")
    return any(w in n for w in PROPERTY_WORDS) and not any(w in n for w in NOT_PROPERTY)


def property_brand(name: str, address: str | None = None) -> str:
    """物业品牌：已知品牌优先；否则取"XX物业"，去掉"北京市""北京"前缀；都没有就用括号前的名称。"""
    n = _BRACKETS.sub("", to_halfwidth(name or "")).strip()
    for b in KNOWN_BRANDS:
        if b.lower() in n.lower():
            return b + "物业"
    m = re.search(r"(.{2,12}?物业)", n)
    brand = m.group(1) if m else n
    brand = re.sub(r"^北京市?", "", brand)
    if not brand or brand in GENERIC_NAMES or len(brand) <= 2:
        # "物业服务中心"这类泛称不是品牌：用完整名称，名称本身也是泛称时再带上地址，避免不同地方的点被并成一家
        full = to_halfwidth(name or "").strip()
        if _BRACKETS.sub("", full).strip() in GENERIC_NAMES and address:
            full += f"({to_halfwidth(address).strip()[:16]})"
        return full
    return brand


def building_base(name: str) -> str:
    """楼名去掉分座、分期等后缀：国贸大厦A座 → 国贸大厦。"""
    n = _BRACKETS.sub("", to_halfwidth(name or "")).strip()
    for _ in range(2):
        n = _BUILDING_SUFFIX.sub("", n).strip("-· ")
    return n


def match(office_name: str, prop_name: str, prop_address: str | None, distance_m: float | None
          ) -> tuple[str, float] | None:
    """判断物业是否管理这栋楼，返回 (method, confidence) 或 None。"""
    if distance_m is None:
        return None
    base = building_base(office_name)
    if len(base) >= MIN_NAME_LEN and distance_m <= 1000:
        if prop_address and base in to_halfwidth(prop_address):
            return "address", 0.9
        if base in to_halfwidth(prop_name):
            return "name", 0.85
    residential = to_halfwidth(prop_name + (prop_address or ""))
    if distance_m <= 80 and not any(w in residential for w in RESIDENTIAL_WORDS):
        return "nearby", 0.5
    return None
