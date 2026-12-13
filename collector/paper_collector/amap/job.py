"""高德 POI 采集：规划网格、按任务逐页采集、满了就四叉树拆分。"""
from __future__ import annotations

import json
import logging

from ..config import STATE_DIR, Settings, load_categories
from ..pipeline.normalizer import detect_district, split_phones
from ..store.lead_store import LeadStore, RawLead
from ..store.task_store import TaskStore
from .client import PAGE_SIZE, AmapClient, AmapError, QuotaExceeded
from .grid import BEIJING_BBOX, Cell, bbox_of_polyline, plan_grid

log = logging.getLogger(__name__)

# 同一组条件最多翻页拿到约 200 条，达到就拆分
# TODO(确认)：以高德文档的实际上限为准
MAX_RESULTS = 200
MAX_PAGES = MAX_RESULTS // PAGE_SIZE
MAX_DEPTH = 8          # 5km 拆 8 次约 20 米，再满就不拆了
STAR_WORDS = ("五星级", "四星级", "三星级")


def category_config(category: str) -> dict:
    cats = load_categories()["amap"]
    if category not in cats:
        raise SystemExit(f"未知类别 {category}，可选：{', '.join(cats)}")
    return cats[category]


def district_bbox(client: AmapClient, district: str) -> tuple[float, float, float, float]:
    """行政区外包矩形，查一次后缓存在 .state/districts.json。"""
    cache_path = STATE_DIR / "districts.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    if district not in cache:
        cache[district] = bbox_of_polyline(client.district_polyline(district))
        STATE_DIR.mkdir(exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return tuple(cache[district])


def plan(conn, s: Settings, category: str, district: str | None, bbox: tuple | None,
         cell_km: float) -> int:
    cfg = category_config(category)
    region = district or ("bbox" if bbox else "北京市")
    tasks = TaskStore(conn)
    if tasks.has_plan("amap", category, region):
        log.info("已规划过 %s / %s，跳过（幂等）", category, region)
        return 0
    if bbox is None:
        bbox = district_bbox(AmapClient(s), district) if district else BEIJING_BBOX
    cells = plan_grid(bbox, cell_km)
    tasks.add_cells("amap", category, cfg["types"], cfg.get("keywords"), region, cells)
    conn.commit()
    return len(cells)


def poi_to_lead(poi: dict, category: str) -> RawLead | None:
    name = (poi.get("name") or "").strip()
    if not name:
        return None
    lng = lat = None
    if poi.get("location") and "," in poi["location"]:
        lng, lat = (float(x) for x in poi["location"].split(",")[:2])
    poi_type = poi.get("type") or ""
    if category == "hotel" and ("度假村" in name or "度假村" in poi_type):
        category = "resort"
    business = poi.get("business") or {}
    tel = business.get("tel") if isinstance(business, dict) else None
    address = poi.get("address") if isinstance(poi.get("address"), str) else None
    return RawLead(
        source="amap",
        source_ref=poi["id"],
        url=f"https://www.amap.com/place/{poi['id']}",
        raw=poi,
        name=name,
        category=category,
        sub_category=poi_type.split(";")[-1] if poi_type else None,
        district=detect_district(poi.get("adname"), address),
        address=address,
        lng=lng,
        lat=lat,
        phones=split_phones(tel if isinstance(tel, str) else None),
        scale_note=next((w for w in STAR_WORDS if w in poi_type), None),
    )


def _run_task(conn, client: AmapClient, task: dict) -> tuple[int, int]:
    """采一个格子，返回 (写入条数, 新建线索数)。"""
    tasks, leads = TaskStore(conn), LeadStore(conn)
    cell = Cell(float(task["min_lng"]), float(task["min_lat"]),
                float(task["max_lng"]), float(task["max_lat"]))
    tasks.mark_running(task["id"])
    conn.commit()
    saved = created = 0
    page = task["page_done"] + 1
    while True:
        data = client.polygon_search(cell.polygon(), task["type_code"], task["keywords"], page)
        pois = data.get("pois") or []
        count = int(data.get("count") or 0)
        # 第 1 页就显示总数达到上限，直接拆分，省配额
        if page == 1 and count >= MAX_RESULTS and task["depth"] < MAX_DEPTH:
            tasks.split(task, cell.quarters(), count)
            conn.commit()
            return 0, 0
        ids = []
        for poi in pois:
            lead = poi_to_lead(poi, task["category"])
            if lead:
                lead_id, is_new = leads.upsert(lead)
                ids.append(lead_id)
                saved += 1
                created += is_new
        leads.rescore(ids)
        tasks.page_done(task["id"], page, count)
        conn.commit()
        if len(pois) < PAGE_SIZE:
            tasks.mark_done(task["id"])
            conn.commit()
            return saved, created
        if page >= MAX_PAGES:
            # 翻到上限还是满页：格子里的数据可能没取全，拆开重采（已写入的按 POI id 去重）
            if task["depth"] < MAX_DEPTH:
                tasks.split(task, cell.quarters(), count)
            else:
                tasks.mark_done(task["id"], "已到最大拆分深度，可能未取全")
            conn.commit()
            return saved, created
        page += 1


def collect(conn, s: Settings, category: str | None, limit: int | None,
            max_tasks: int | None, retry_failed: bool) -> dict:
    client = AmapClient(s, daily_limit=limit)
    tasks = TaskStore(conn)
    stats = {"tasks": 0, "saved": 0, "created": 0, "failed": 0}
    failed_ids: set[int] = set()   # 本次运行中失败过的不再重取
    while max_tasks is None or stats["tasks"] < max_tasks:
        task = tasks.next_task("amap", category, retry_failed, failed_ids)
        if not task:
            log.info("没有待采任务了")
            break
        try:
            saved, created = _run_task(conn, client, task)
            stats["saved"] += saved
            stats["created"] += created
            log.info("任务 %s（%s depth=%s）完成：写入 %s，新建 %s", task["id"], task["category"],
                     task["depth"], saved, created)
        except QuotaExceeded as e:
            conn.rollback()
            log.warning("配额用完，退出，下次从断点继续：%s", e)
            break
        except AmapError as e:
            conn.rollback()
            tasks.mark_failed(task["id"], str(e))
            conn.commit()
            stats["failed"] += 1
            failed_ids.add(task["id"])
            log.error("任务 %s 失败：%s", task["id"], e)
        stats["tasks"] += 1
    stats["calls_today"] = client.counter.used()
    return stats
