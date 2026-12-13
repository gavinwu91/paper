"""link-property：推测物业公司管理哪些写字楼，写入 lead_relation，并给物业公司统一品牌。

可重复执行：先删掉上次自动推测、未经人工核实的关系，再重新计算。
"""
from __future__ import annotations

import logging
from collections import defaultdict

from ..pipeline.geo import distance_m
from ..pipeline.property_link import is_property_company, match, property_brand
from .lead_store import LeadStore

log = logging.getLogger(__name__)

CELL = 0.012   # 网格索引的格子约 1 km，查周围 3×3 格覆盖 1000 米匹配半径


def _key(lng: float, lat: float) -> tuple[int, int]:
    return int(lng / CELL), int(lat / CELL)


def link_property(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, address, lng, lat FROM sales_lead WHERE category='property'"
                    " AND lng IS NOT NULL AND status NOT IN ('无效')")
        props = [r for r in cur.fetchall() if is_property_company(r["name"])]
        cur.execute("SELECT id, name, lng, lat FROM sales_lead WHERE category='office' AND lng IS NOT NULL")
        offices = cur.fetchall()

    grid: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for p in props:
        grid[_key(float(p["lng"]), float(p["lat"]))].append(p)

    relations = []
    for o in offices:
        olng, olat = float(o["lng"]), float(o["lat"])
        kx, ky = _key(olng, olat)
        strong, nearest = [], None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p in grid.get((kx + dx, ky + dy), ()):
                    d = distance_m(olng, olat, float(p["lng"]), float(p["lat"]))
                    m = match(o["name"], p["name"], p["address"], d)
                    if not m:
                        continue
                    if m[0] == "nearby":
                        if nearest is None or d < nearest[2]:
                            nearest = (p["id"], m, d)
                    else:
                        strong.append((p["id"], m, d))
        # 有地址或名称证据时不要距离推测；否则只取最近的一家
        for pid, (method, conf), d in strong or ([nearest] if nearest else []):
            relations.append((pid, o["id"], method, conf, round(d)))

    store = LeadStore(conn)
    with conn.cursor() as cur:
        removed = cur.execute("DELETE FROM lead_relation WHERE relation='manages' AND NOT verified AND method<>'manual'")
        if relations:
            cur.executemany(
                "INSERT IGNORE INTO lead_relation (from_lead_id, to_lead_id, relation, method, confidence, distance_m)"
                " VALUES (%s, %s, 'manages', %s, %s, %s)", relations)
        cur.executemany("UPDATE sales_lead SET brand=%s WHERE id=%s",
                        [(property_brand(p["name"], p["address"])[:100], p["id"]) for p in props])
    store.update_chain_sizes()
    rescored = store.rescore()
    conn.commit()

    by_method = defaultdict(int)
    for r in relations:
        by_method[r[2]] += 1
    return {"property_companies": len(props), "offices": len(offices), "relations": len(relations),
            "by_method": dict(by_method), "offices_linked": len({r[1] for r in relations}),
            "removed_old": removed, "rescored": rescored}
