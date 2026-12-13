"""网格规划与四叉树拆分。纯函数。"""
from __future__ import annotations

import math
from dataclasses import dataclass

# 北京市外包矩形（GCJ-02 近似）
BEIJING_BBOX = (115.42, 39.44, 117.51, 41.06)
KM_PER_DEG_LAT = 111.0


@dataclass(frozen=True)
class Cell:
    min_lng: float
    min_lat: float
    max_lng: float
    max_lat: float

    def polygon(self) -> str:
        """高德矩形写法：左上角|右下角，坐标保留 6 位小数。"""
        return f"{self.min_lng:.6f},{self.max_lat:.6f}|{self.max_lng:.6f},{self.min_lat:.6f}"

    def quarters(self) -> list["Cell"]:
        mid_lng = (self.min_lng + self.max_lng) / 2
        mid_lat = (self.min_lat + self.max_lat) / 2
        return [
            Cell(self.min_lng, mid_lat, mid_lng, self.max_lat),
            Cell(mid_lng, mid_lat, self.max_lng, self.max_lat),
            Cell(self.min_lng, self.min_lat, mid_lng, mid_lat),
            Cell(mid_lng, self.min_lat, self.max_lng, mid_lat),
        ]


def plan_grid(bbox: tuple[float, float, float, float], cell_km: float = 5.0) -> list[Cell]:
    """把 (min_lng, min_lat, max_lng, max_lat) 切成约 cell_km × cell_km 的格子。"""
    min_lng, min_lat, max_lng, max_lat = bbox
    if min_lng >= max_lng or min_lat >= max_lat:
        raise ValueError(f"范围不合法: {bbox}")
    mid_lat = (min_lat + max_lat) / 2
    km_per_deg_lng = KM_PER_DEG_LAT * math.cos(math.radians(mid_lat))
    cols = max(1, math.ceil((max_lng - min_lng) * km_per_deg_lng / cell_km))
    rows = max(1, math.ceil((max_lat - min_lat) * KM_PER_DEG_LAT / cell_km))
    dlng = (max_lng - min_lng) / cols
    dlat = (max_lat - min_lat) / rows
    return [
        Cell(round(min_lng + c * dlng, 6), round(min_lat + r * dlat, 6),
             round(min_lng + (c + 1) * dlng, 6), round(min_lat + (r + 1) * dlat, 6))
        for r in range(rows) for c in range(cols)
    ]


def bbox_of_polyline(polyline: str) -> tuple[float, float, float, float]:
    """高德行政区 polyline（"lng,lat;lng,lat|..."）的外包矩形。"""
    lngs, lats = [], []
    for part in polyline.replace("|", ";").split(";"):
        if "," in part:
            lng, lat = part.split(",")
            lngs.append(float(lng))
            lats.append(float(lat))
    if not lngs:
        raise ValueError("polyline 为空")
    return min(lngs), min(lats), max(lngs), max(lats)
