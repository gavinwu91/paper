"""高德 Web 服务客户端：限速、每日配额、限流退避。

TODO(确认)：写代码时按记忆实现，开跑前对照 lbs.amap.com 的 POI 2.0 文档核对参数与返回字段。
"""
from __future__ import annotations

import datetime as dt
import json
import time

import requests

from ..config import STATE_DIR, Settings

POLYGON_URL = "https://restapi.amap.com/v5/place/polygon"
DISTRICT_URL = "https://restapi.amap.com/v3/config/district"
PAGE_SIZE = 25                      # v5 单页上限
QPS_CODES = {"10004", "10014", "10015", "10019", "10020", "10021"}   # 访问过快、并发超限
FATAL_CODES = {"10001", "10002", "10003", "10005", "10009", "10044", "10045"}  # Key 无效、配额用完等


class QuotaExceeded(Exception):
    """达到每日调用上限（本地上限或高德返回的配额错误），应退出等明天。"""


class AmapError(Exception):
    pass


class DailyCounter:
    """当天已调用次数，存在 collector/.state/amap_calls.json，跨进程累计。"""

    def __init__(self, limit: int):
        self.limit = limit
        self.path = STATE_DIR / "amap_calls.json"

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def used(self) -> int:
        return self._read().get(dt.date.today().isoformat(), 0)

    def take(self) -> None:
        today = dt.date.today().isoformat()
        data = self._read()
        if data.get(today, 0) >= self.limit:
            raise QuotaExceeded(f"今日已调用 {data.get(today, 0)} 次，达到上限 {self.limit}")
        data = {today: data.get(today, 0) + 1}
        STATE_DIR.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(data))


class AmapClient:
    def __init__(self, s: Settings, daily_limit: int | None = None,
                 session: requests.Session | None = None):
        if not s.amap_key:
            raise SystemExit("缺少 AMAP_KEY，请在环境变量或 collector/.env 中设置")
        self.key = s.amap_key
        self.interval = s.amap_interval_ms / 1000
        self.counter = DailyCounter(daily_limit or s.amap_daily_limit)
        self.http = session or requests.Session()
        self.http.headers["User-Agent"] = s.user_agent
        self._last = 0.0

    def _get(self, url: str, params: dict) -> dict:
        params = {**params, "key": self.key}
        for attempt in range(4):           # 首次 + 最多 3 次重试
            self.counter.take()
            wait = self.interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                resp = self.http.get(url, params=params, timeout=15)
                resp.raise_for_status()
                data = resp.json()
            except (requests.RequestException, ValueError) as e:
                if attempt == 3:
                    raise AmapError(f"请求失败: {e}") from e
                time.sleep(2 ** attempt)
                continue
            if str(data.get("status")) == "1":
                return data
            code = str(data.get("infocode"))
            info = data.get("info")
            if code in FATAL_CODES:
                raise QuotaExceeded(f"高德返回 {code} {info}")
            if code in QPS_CODES and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            raise AmapError(f"高德返回 {code} {info}")
        raise AmapError("重试次数用完")

    def polygon_search(self, polygon: str, types: str, keywords: str | None, page: int) -> dict:
        params = {
            "polygon": polygon,
            "types": types,
            "page_size": PAGE_SIZE,
            "page_num": page,
            "show_fields": "business",
        }
        if keywords:
            params["keywords"] = keywords
        return self._get(POLYGON_URL, params)

    def district_polyline(self, name: str) -> str:
        data = self._get(DISTRICT_URL, {"keywords": name, "subdistrict": 0,
                                        "extensions": "all", "filter": "110000"})
        districts = data.get("districts") or []
        if not districts or not districts[0].get("polyline"):
            raise AmapError(f"找不到行政区边界: {name}")
        return districts[0]["polyline"]
