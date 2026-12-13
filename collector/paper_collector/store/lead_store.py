"""线索写入：去重合并为 sales_lead，追加 lead_source 和 lead_contact，打分。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import pymysql

from ..pipeline import scorer
from ..pipeline.deduplicator import Candidate, find_match
from ..pipeline.normalizer import Phone, extract_brand, normalize_name

# 字段取值优先级：人工 > 官网 > 高德 > 开放数据（PLAN 6.2）
SOURCE_PRIORITY = {"manual": 4, "website": 3, "amap": 2, "baidu": 2, "tencent": 2, "open_data": 1}
MERGE_FIELDS = ("name", "normalized_name", "brand", "category", "sub_category", "district",
                "address", "lng", "lat", "website", "scale_note")
# 粗筛候选范围：约 ±330 米纬度、±340 米经度（北京纬度下），再精确算距离
NEAR_DLAT = 0.003
NEAR_DLNG = 0.004


@dataclass
class Contact:
    contact_type: str          # phone / mobile / email / website / wechat / form
    value: str
    purpose: str = "未知"
    is_personal: bool = False
    source_url: str | None = None


@dataclass
class RawLead:
    """一个来源的一条原始记录，已做基本解析。"""
    source: str
    source_ref: str
    name: str
    category: str
    url: str | None = None
    raw: dict | None = None
    sub_category: str | None = None
    district: str | None = None
    address: str | None = None
    lng: float | None = None
    lat: float | None = None
    phones: list[Phone] = field(default_factory=list)
    website: str | None = None
    scale_note: str | None = None
    contacts: list[Contact] = field(default_factory=list)

    def fields(self) -> dict:
        return {
            "name": self.name[:160],
            "normalized_name": normalize_name(self.name)[:160],
            "brand": (extract_brand(self.name) or "")[:100] or None,
            "category": self.category,
            "sub_category": (self.sub_category or "")[:60] or None,
            "district": self.district,
            "address": (self.address or "")[:300] or None,
            "lng": self.lng,
            "lat": self.lat,
            "website": (self.website or "")[:300] or None,
            "scale_note": (self.scale_note or "")[:200] or None,
        }

    def all_contacts(self) -> list[Contact]:
        result = [Contact(p.kind, p.value, "未知", p.is_personal, self.url) for p in self.phones]
        if self.website:
            result.append(Contact("website", self.website, "未知", False, self.url))
        return result + self.contacts


def _empty(v) -> bool:
    return v is None or v == ""


class LeadStore:
    def __init__(self, conn: pymysql.Connection):
        self.conn = conn

    # ---------- 写入 ----------

    def upsert(self, lead: RawLead) -> tuple[int, bool]:
        """返回 (lead_id, 是否新建)。调用方负责 commit。"""
        values = lead.fields()
        lead_id = self._find_by_source(lead.source, lead.source_ref)
        if lead_id is None:
            phones = {p.value for p in lead.phones}
            lead_id = find_match(values["normalized_name"], lead.lng, lead.lat, phones,
                                 self._candidates(values["normalized_name"], lead.lng, lead.lat))
        created = lead_id is None
        if created:
            lead_id = self._insert(values)
        else:
            self._merge(lead_id, values, SOURCE_PRIORITY.get(lead.source, 0))
        self.save_source(lead_id, lead)
        self.add_contacts(lead_id, lead.all_contacts())
        return lead_id, created

    def add_contacts(self, lead_id: int, contacts: list[Contact]) -> int:
        added = 0
        with self.conn.cursor() as cur:
            for c in contacts:
                added += cur.execute(
                    "INSERT IGNORE INTO lead_contact (lead_id, contact_type, contact_value, purpose,"
                    " is_personal, source_url) VALUES (%s, %s, %s, %s, %s, %s)",
                    (lead_id, c.contact_type, c.value[:300], c.purpose, c.is_personal,
                     (c.source_url or "")[:500] or None))
        self._refresh_phone_summary(lead_id)
        return added

    def _find_by_source(self, source: str, ref: str) -> int | None:
        with self.conn.cursor() as cur:
            cur.execute("SELECT lead_id FROM lead_source WHERE source=%s AND source_ref=%s",
                        (source, ref))
            row = cur.fetchone()
        return row["lead_id"] if row else None

    def _candidates(self, normalized_name: str, lng, lat) -> list[Candidate]:
        with self.conn.cursor() as cur:
            if lng is None or lat is None:
                cur.execute("SELECT id, normalized_name, lng, lat FROM sales_lead"
                            " WHERE normalized_name=%s LIMIT 2", (normalized_name,))
                return [Candidate(r["id"], r["normalized_name"], r["lng"], r["lat"], frozenset())
                        for r in cur.fetchall()]
            cur.execute(
                "SELECT id, normalized_name, lng, lat FROM sales_lead"
                " WHERE lat BETWEEN %s AND %s AND lng BETWEEN %s AND %s",
                (lat - NEAR_DLAT, lat + NEAR_DLAT, lng - NEAR_DLNG, lng + NEAR_DLNG))
            rows = cur.fetchall()
            if not rows:
                return []
            ids = [r["id"] for r in rows]
            cur.execute(
                "SELECT lead_id, contact_value FROM lead_contact"
                f" WHERE contact_type IN ('phone','mobile') AND lead_id IN ({','.join(['%s'] * len(ids))})",
                ids)
            phones: dict[int, set[str]] = {}
            for r in cur.fetchall():
                phones.setdefault(r["lead_id"], set()).add(r["contact_value"])
        return [Candidate(r["id"], r["normalized_name"], r["lng"], r["lat"],
                          frozenset(phones.get(r["id"], ()))) for r in rows]

    def _insert(self, values: dict) -> int:
        cols = ", ".join(values)
        with self.conn.cursor() as cur:
            cur.execute(f"INSERT INTO sales_lead ({cols}) VALUES ({', '.join(['%s'] * len(values))})",
                        list(values.values()))
            return cur.lastrowid

    def _merge(self, lead_id: int, values: dict, priority: int) -> None:
        with self.conn.cursor() as cur:
            cur.execute(f"SELECT {', '.join(MERGE_FIELDS)} FROM sales_lead WHERE id=%s", (lead_id,))
            current = cur.fetchone()
            cur.execute("SELECT DISTINCT source FROM lead_source WHERE lead_id=%s", (lead_id,))
            existing_priority = max((SOURCE_PRIORITY.get(r["source"], 0) for r in cur.fetchall()),
                                    default=0)
            updates = {k: v for k, v in values.items()
                       if not _empty(v) and (_empty(current[k]) or priority >= existing_priority)}
            if updates:
                sets = ", ".join(f"{k}=%s" for k in updates)
                cur.execute(f"UPDATE sales_lead SET {sets} WHERE id=%s", [*updates.values(), lead_id])

    def save_source(self, lead_id: int, lead: RawLead) -> None:
        raw = json.dumps(lead.raw, ensure_ascii=False) if lead.raw is not None else None
        with self.conn.cursor() as cur:
            cur.execute(
                "INSERT INTO lead_source (lead_id, source, source_ref, url, raw) VALUES (%s, %s, %s, %s, %s)"
                " ON DUPLICATE KEY UPDATE url=VALUES(url), raw=VALUES(raw), fetched_at=CURRENT_TIMESTAMP",
                (lead_id, lead.source, lead.source_ref[:100], (lead.url or "")[:500] or None, raw))

    def _refresh_phone_summary(self, lead_id: int) -> None:
        """sales_lead.phone 只汇总非个人的座机，个人手机号不进入汇总字段。"""
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT contact_value FROM lead_contact WHERE lead_id=%s AND contact_type='phone'"
                " AND NOT is_personal AND NOT do_not_contact ORDER BY id", (lead_id,))
            summary = ",".join(r["contact_value"] for r in cur.fetchall())[:200] or None
            cur.execute("UPDATE sales_lead SET phone=%s WHERE id=%s", (summary, lead_id))

    # ---------- 连锁与打分 ----------

    def update_chain_sizes(self) -> int:
        with self.conn.cursor() as cur:
            return cur.execute(
                "UPDATE sales_lead l JOIN (SELECT brand, COUNT(*) n FROM sales_lead"
                " WHERE brand IS NOT NULL AND brand <> '' GROUP BY brand) t ON l.brand = t.brand"
                " SET l.chain_size = t.n WHERE NOT (l.chain_size <=> t.n)")

    def rescore(self, lead_ids: list[int] | None = None) -> int:
        where, params = "", []
        if lead_ids is not None:
            if not lead_ids:
                return 0
            where = f"WHERE l.id IN ({','.join(['%s'] * len(lead_ids))})"
            params = list(lead_ids)
        with self.conn.cursor() as cur:
            cur.execute(f"""
                SELECT l.id, l.category, l.name, l.sub_category, l.scale_note, l.chain_size,
                       l.website, l.status, l.score,
                  EXISTS(SELECT 1 FROM lead_contact c WHERE c.lead_id=l.id AND c.contact_type='phone'
                         AND NOT c.do_not_contact) AS has_landline,
                  EXISTS(SELECT 1 FROM lead_contact c WHERE c.lead_id=l.id AND c.contact_type='email'
                         AND c.purpose IN ('商务合作','采购') AND NOT c.is_personal
                         AND NOT c.do_not_contact) AS has_biz_email,
                  EXISTS(SELECT 1 FROM tender_notice t WHERE t.lead_id=l.id) AS in_tender
                FROM sales_lead l {where}""", params)
            changes = []
            for r in cur.fetchall():
                s = scorer.score(scorer.ScoreInput(
                    category=r["category"], name=r["name"], sub_category=r["sub_category"],
                    scale_note=r["scale_note"], has_landline=bool(r["has_landline"]),
                    has_website=bool(r["website"]), has_business_email=bool(r["has_biz_email"]),
                    chain_size=r["chain_size"], in_tender=bool(r["in_tender"]),
                    do_not_contact=r["status"] == "勿扰"))
                if s != r["score"]:
                    changes.append((s, r["id"]))
            if changes:
                cur.executemany("UPDATE sales_lead SET score=%s WHERE id=%s", changes)
        return len(changes)
