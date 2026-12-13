from paper_collector.pipeline.property_link import building_base, is_property_company, match, property_brand


def test_is_property_company():
    assert is_property_company("北京祥和物业管理有限公司")
    assert is_property_company("宏城花园物业服务处")
    assert is_property_company("远洋一方嘉园物业管理中心")
    assert not is_property_company("21世纪不动产(像素店)")
    assert not is_property_company("丰巢快递柜(西坝河北里物业小区店)")
    assert not is_property_company("i换电东坝康静里小区内物业楼南侧")
    assert not is_property_company("某某大酒店")


def test_property_brand():
    assert property_brand("北京祥和物业管理有限公司") == "祥和物业"
    assert property_brand("万科观承别墅物业服务中心") == "万科物业"
    assert property_brand("北京市首开鸿城物业(望京项目)") == "首开物业"
    assert property_brand("e世界财富中心物业") == "e世界财富中心物业"
    assert property_brand("物业服务中心(丰泰中心)") == "物业服务中心(丰泰中心)"
    assert property_brand("物业服务中心", "东三环中路甲8号院") == "物业服务中心(东三环中路甲8号院)"


def test_building_base():
    assert building_base("丰苑大厦C座") == "丰苑大厦"
    assert building_base("中汇广场A座") == "中汇广场"
    assert building_base("小营路8号A座") == "小营路8号"
    assert building_base("华实大厦(屯绢胡同)") == "华实大厦"
    assert building_base("鹏龙大厦") == "鹏龙大厦"


def test_match_rules():
    assert match("正仁大厦", "北京祥和物业管理有限公司", "崇文门外大街9号正仁大厦9层", 30) == ("address", 0.9)
    assert match("e世界财富中心", "e世界财富中心物业", "中关村大街11号", 400) == ("name", 0.85)
    assert match("某某大厦", "某物业", "别的路1号", 60) == ("nearby", 0.5)
    assert match("某某大厦", "某物业", "别的路1号", 200) is None
    assert match("正仁大厦", "某物业", "正仁大厦9层", 5000) is None     # 同名楼在别处，不配
    assert match("A座", "某物业", "A座", 500) is None                  # 楼名太短不按名称匹配


def test_residential_property_not_matched_by_distance():
    assert match("北海明珠合美国际C座", "双柳巷小区物业管理中心存车处", "双柳巷小区", 65) is None
    assert match("开阳里六区8号楼A座", "右外关厢永乐居物业客户服务部", "开阳里小区六区", 73) is None


def test_agency_is_not_property():
    assert not is_property_company("朴邻万科物业二手房专营店(万科红大厦店)")
    assert is_property_company("万科物业服务中心")
