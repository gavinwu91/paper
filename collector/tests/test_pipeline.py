from paper_collector.amap.grid import Cell, bbox_of_polyline, plan_grid
from paper_collector.amap.job import poi_to_lead
from paper_collector.pipeline.deduplicator import Candidate, find_match
from paper_collector.pipeline.geo import distance_m, wgs84_to_gcj02
from paper_collector.pipeline.normalizer import (detect_district, extract_brand, normalize_name,
                                                 split_phones)
from paper_collector.pipeline.scorer import ScoreInput, score


# ---------- Normalizer ----------

def test_normalize_name_removes_branch_and_fullwidth():
    assert normalize_name("如家酒店（北京国贸店）") == "如家酒店"
    assert normalize_name("ＡＢＣ 大酒店【朝阳】") == "abc大酒店"


def test_extract_brand():
    assert extract_brand("汉庭酒店(北京望京店)") == "汉庭酒店"
    assert extract_brand("北京饭店") == "北京饭店"


def test_split_phones_landline_and_mobile():
    phones = split_phones("010-65051234;138 0013 8000；+8613900001111,010-65051234")
    assert [(p.value, p.kind, p.is_personal) for p in phones] == [
        ("01065051234", "phone", False),
        ("13800138000", "mobile", True),
        ("13900001111", "mobile", True),
    ]
    assert split_phones(None) == []
    assert split_phones("[]") == []


def test_split_phones_drops_names_and_adds_area_code():
    phones = split_phones("吴老师62758587，常老师010-62289113转801；王丹,13800138000")
    assert [p.value for p in phones] == ["01062758587", "01062289113", "13800138000"]
    assert split_phones("+86 10 6505 1234")[0].value == "01065051234"


def test_detect_district():
    assert detect_district("朝阳区") == "朝阳区"
    assert detect_district(None, "北京市海淀区中关村大街1号") == "海淀区"
    assert detect_district(None, "顺义后沙峪") == "顺义区"
    assert detect_district(None, "天津市") is None
    assert detect_district(None, "北京经济技术开发区消防救援支队") == "大兴区"


# ---------- Deduplicator ----------

def test_same_name_within_100m_matches():
    c = [Candidate(7, "如家酒店", 116.4500, 39.9100, frozenset())]
    assert find_match("如家酒店", 116.4505, 39.9100, set(), c) == 7       # 约 43 米
    assert find_match("如家酒店", 116.4530, 39.9100, set(), c) is None    # 约 256 米


def test_same_phone_within_300m_matches():
    c = [Candidate(9, "甲", 116.4500, 39.9100, frozenset({"01065051234"}))]
    assert find_match("乙", 116.4525, 39.9100, {"01065051234"}, c) == 9    # 约 213 米
    assert find_match("乙", 116.4550, 39.9100, {"01065051234"}, c) is None
    assert find_match("乙", 116.4525, 39.9100, {"01000000000"}, c) is None


def test_candidate_without_coordinates_needs_coordinates_to_match():
    c = [Candidate(1, "如家酒店", None, None, frozenset())]
    assert find_match("如家酒店", 116.45, 39.91, set(), c) is None


def test_source_without_coordinates_matches_unique_name():
    one = [Candidate(1, "北京市某医院", 116.4, 39.9, frozenset())]
    assert find_match("北京市某医院", None, None, set(), one) == 1
    two = one + [Candidate(2, "北京市某医院", 116.5, 39.8, frozenset())]
    assert find_match("北京市某医院", None, None, set(), two) is None


def test_distance():
    assert abs(distance_m(116.0, 40.0, 116.0, 40.001) - 111.2) < 1


def test_wgs84_to_gcj02_offset_in_beijing():
    lng, lat = wgs84_to_gcj02(116.397, 39.908)
    assert 300 < distance_m(116.397, 39.908, lng, lat) < 800


# ---------- Scorer ----------

def test_score_generic_hotel_type_is_not_premium():
    assert score(ScoreInput("hotel", name="如家酒店", sub_category="宾馆酒店")) == 40
    assert score(ScoreInput("hotel", name="某酒店", sub_category="五星级宾馆")) == 50
    assert score(ScoreInput("hotel", name="北京某宾馆", sub_category="宾馆酒店")) == 50


def test_invalid_phone_fragments_dropped():
    assert [p.value for p in split_phones("021-80187829,181753;12345")] == ["02180187829"]
    assert [p.value for p in split_phones("400-820-8820")] == ["4008208820"]


def test_score_rules():
    assert score(ScoreInput("hotel")) == 40
    assert score(ScoreInput("hotel", name="北京国际大酒店", has_landline=True, has_website=True,
                            has_business_email=True, chain_size=12, in_tender=True)) == 100
    assert score(ScoreInput("property", has_landline=True, chain_size=3)) == 55
    assert score(ScoreInput("leisure")) == 15
    assert score(ScoreInput("hotel", name="五星级", do_not_contact=True)) == 0


# ---------- GridPlanner ----------

def test_plan_grid_covers_bbox():
    cells = plan_grid((116.0, 39.8, 116.2, 39.9), cell_km=5)
    # 宽约 17km → 4 列，高约 11km → 3 行
    assert len(cells) == 12
    assert cells[0].min_lng == 116.0 and cells[0].min_lat == 39.8
    assert cells[-1].max_lng == 116.2 and cells[-1].max_lat == 39.9


def test_quarters_and_polygon():
    cell = Cell(116.0, 39.0, 117.0, 40.0)
    q = cell.quarters()
    assert len(q) == 4
    assert {(c.min_lng, c.min_lat) for c in q} == {(116.0, 39.5), (116.5, 39.5), (116.0, 39.0), (116.5, 39.0)}
    assert cell.polygon() == "116.000000,40.000000|117.000000,39.000000"


def test_bbox_of_polyline():
    assert bbox_of_polyline("116.1,39.9;116.5,40.2|116.3,39.8") == (116.1, 39.8, 116.5, 40.2)


# ---------- 高德 POI 解析 ----------

def test_poi_to_lead():
    poi = {"id": "B000A1", "name": "某某度假村(顺义店)", "type": "住宿服务;宾馆酒店;四星级宾馆",
           "typecode": "100102", "address": "后沙峪镇1号", "location": "116.55,40.10",
           "adname": "顺义区", "business": {"tel": "010-80001234;13800138000"}}
    lead = poi_to_lead(poi, "hotel")
    assert lead.category == "resort"
    assert lead.sub_category == "四星级宾馆"
    assert lead.scale_note == "四星级"
    assert lead.district == "顺义区"
    assert (lead.lng, lead.lat) == (116.55, 40.10)
    assert lead.fields()["normalized_name"] == "某某度假村"
    assert [p.kind for p in lead.phones] == ["phone", "mobile"]


def test_poi_address_may_be_list():
    lead = poi_to_lead({"id": "x", "name": "某物业", "address": [], "location": ""}, "property")
    assert lead.address is None and lead.lng is None
