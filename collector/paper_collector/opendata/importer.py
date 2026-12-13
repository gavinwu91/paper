"""导入北京市公共数据开放平台手动下载的 CSV / Excel（如"宾馆酒店"数据集）。

列名按常见写法自动识别，识别不了的用 --map 指定，如 --map name=酒店名称 --map lng=经度。
TODO(确认)：拿到实际文件后核对列名和坐标系（--coord）。
"""
from __future__ import annotations

import csv
import logging
from pathlib import Path

from ..pipeline.geo import to_gcj02
from ..pipeline.normalizer import detect_district, split_phones
from ..store.lead_store import LeadStore, RawLead

log = logging.getLogger(__name__)

COLUMN_ALIASES = {
    "id": ("id", "ID", "编号", "序号"),
    "name": ("名称", "酒店名称", "宾馆名称", "单位名称", "机构名称", "name"),
    "address": ("地址", "详细地址", "address"),
    "district": ("区划", "所属区", "区县", "所在区", "行政区划", "区"),
    "street": ("街道", "所属街道", "街乡"),
    "type": ("酒店类型", "类型", "类别"),
    "lng": ("经度", "lng", "lon", "longitude", "X"),
    "lat": ("纬度", "lat", "latitude", "Y"),
    "phone": ("电话", "联系电话", "phone"),
}


def read_rows(path: Path) -> list[dict]:
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        ws = load_workbook(path, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        header = [str(h).strip() if h is not None else "" for h in rows[0]]
        return [dict(zip(header, r)) for r in rows[1:] if any(v not in (None, "") for v in r)]
    for enc in ("utf-8-sig", "gb18030"):
        try:
            with open(path, encoding=enc, newline="") as f:
                return [{k.strip(): v for k, v in row.items() if k} for row in csv.DictReader(f)]
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"无法识别文件编码: {path}")


def resolve_columns(header: list[str], overrides: dict[str, str]) -> dict[str, str]:
    cols = {}
    for key, aliases in COLUMN_ALIASES.items():
        if key in overrides:
            cols[key] = overrides[key]
            continue
        for a in aliases:
            if a in header:
                cols[key] = a
                break
    if "name" not in cols:
        raise SystemExit(f"找不到名称列，表头为 {header}，请用 --map name=列名 指定")
    return cols


def _val(row: dict, cols: dict, key: str) -> str | None:
    col = cols.get(key)
    v = row.get(col) if col else None
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def row_to_lead(row: dict, cols: dict, dataset: str, rownum: int, category: str,
                coord: str) -> RawLead | None:
    name = _val(row, cols, "name")
    if not name:
        return None
    lng = lat = None
    try:
        if _val(row, cols, "lng") and _val(row, cols, "lat"):
            lng, lat = to_gcj02(float(_val(row, cols, "lng")), float(_val(row, cols, "lat")), coord)
            lng, lat = round(lng, 6), round(lat, 6)
    except ValueError:
        pass
    address = _val(row, cols, "address")
    sub = _val(row, cols, "type")
    cat = "resort" if category == "hotel" and ("度假村" in name or "度假村" in (sub or "")) else category
    return RawLead(
        source="open_data",
        source_ref=f"{dataset}:{_val(row, cols, 'id') or rownum}",
        url=None,
        raw={k: (str(v) if v is not None else None) for k, v in row.items()},
        name=name,
        category=cat,
        sub_category=sub,
        district=detect_district(_val(row, cols, "district"), address),
        address=address,
        lng=lng,
        lat=lat,
        phones=split_phones(_val(row, cols, "phone")),
    )


def import_file(conn, path: Path, dataset: str | None, category: str, coord: str,
                overrides: dict[str, str]) -> dict:
    rows = read_rows(path)
    if not rows:
        return {"rows": 0}
    cols = resolve_columns(list(rows[0].keys()), overrides)
    log.info("列映射：%s", cols)
    dataset = dataset or path.stem
    store = LeadStore(conn)
    stats = {"rows": len(rows), "saved": 0, "created": 0, "skipped": 0}
    ids = []
    for i, row in enumerate(rows, start=2):   # 行号从 2 开始（第 1 行是表头）
        lead = row_to_lead(row, cols, dataset, i, category, coord)
        if not lead:
            stats["skipped"] += 1
            continue
        lead_id, created = store.upsert(lead)
        ids.append(lead_id)
        stats["saved"] += 1
        stats["created"] += created
        if len(ids) >= 200:
            store.rescore(ids)
            conn.commit()
            ids = []
    store.rescore(ids)
    conn.commit()
    return stats
