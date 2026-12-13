"""去重规则（PLAN 6.2），判断逻辑为纯函数，候选记录由 LeadStore 从数据库取出。

按顺序：
1. 同一个 source + source_ref 已存在 → 更新那条（在 LeadStore 中直接按唯一键查）
2. normalized_name 相同且距离 < 100 米
3. 有一个电话相同且距离 < 300 米
4. 来源没有坐标（如招投标的采购单位）：归一名称完全相同且库里只有一条 → 视为同一家
5. 都不满足 → 新建
"""
from __future__ import annotations

from dataclasses import dataclass

from .geo import distance_m

NAME_RADIUS_M = 100
PHONE_RADIUS_M = 300


@dataclass
class Candidate:
    lead_id: int
    normalized_name: str
    lng: float | None
    lat: float | None
    phones: frozenset[str]


def _near(a_lng, a_lat, b_lng, b_lat, radius: float) -> bool:
    if None in (a_lng, a_lat, b_lng, b_lat):
        return False
    return distance_m(float(a_lng), float(a_lat), float(b_lng), float(b_lat)) < radius


def find_match(normalized_name: str, lng: float | None, lat: float | None,
               phones: set[str], candidates: list[Candidate]) -> int | None:
    if lng is None or lat is None:
        same = [c.lead_id for c in candidates if c.normalized_name == normalized_name]
        return same[0] if len(same) == 1 else None
    for c in candidates:
        if c.normalized_name == normalized_name and _near(lng, lat, c.lng, c.lat, NAME_RADIUS_M):
            return c.lead_id
    for c in candidates:
        if phones & c.phones and _near(lng, lat, c.lng, c.lat, PHONE_RADIUS_M):
            return c.lead_id
    return None
