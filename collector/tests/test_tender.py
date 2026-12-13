import datetime as dt
from decimal import Decimal

from paper_collector.tender import ccgp
from paper_collector.website.extractor import looks_blocked

# 结构仿照 2026-12 的真实页面，内容为虚构
SEARCH_HTML = """
<html><body>
<!-- <div>请输入左侧验证码</div> -->
<ul class="vT-srch-result-list-bid">
  <li>
    <a href="http://www.ccgp.gov.cn/cggg/dfgg/zbgg/202612/t20261210_10000001.htm">
      某环卫中心2027年度保洁用品及公厕<font color=red>卫生纸</font>采购项目中标公告</a>
    <p>一、项目编号：XM001 二、中标（成交）信息 总中标成交金额：190.787万元</p>
    <span>2026.12.10 11:07:49
      | 采购人：北京市某区环境卫生服务中心
      | 代理机构：某招标代理有限公司
      <br/>
      <strong style="font-weight:bolder"> 中标公告 </strong>
      | 北京
      | <strong style="font-weight:bolder"> </strong>
    </span>
  </li>
  <li>
    <a href="http://www.ccgp.gov.cn/cggg/zygg/xjgg/202612/t20261210_10000002.htm">
      某大学大卷<font color=red>卫生纸</font>采购项目询价公告</a>
    <p>于2026年12月21日14点30分（北京时间）前提交响应文件。</p>
    <span>2026.12.10 16:50:46
      | 采购人：某大学
      | 代理机构：某代理公司
      <br/>
      <strong style="font-weight:bolder"> 询价公告 </strong>
      | 山东
      | <strong style="font-weight:bolder"> 货物/清洁用品/卫生用纸制品</strong>
    </span>
  </li>
</ul>
<p class="pager"><script language="javascript">Pager({
    size: 2,
    current: 0,
    prefix: 'data2'});</script></p>
</body></html>
"""

DETAIL_HTML = """
<html><body>
<div class="vF_detail_header"></div>
<div class="table"><table>
  <tr><td>采购项目名称</td><td>保洁用品及公厕卫生纸采购项目</td></tr>
  <tr><td>采购单位</td><td>北京市某区环境卫生服务中心</td></tr>
  <tr><td>行政区域</td><td>北京市</td><td>公告时间</td><td>2026年12月10日 11:07</td></tr>
  <tr><td>总中标金额</td><td>￥190.787000 万元（人民币）</td></tr>
  <tr><td>采购单位地址</td><td>北京市石景山区某路8号</td></tr>
  <tr><td>采购单位联系方式</td><td>张某,010-68680000</td></tr>
</table></div>
<div class="vF_detail_content">
  <p>中标成交供应商名称：北京甲贸易有限公司</p>
  <p>中标金额：70.88万元</p>
  <p>中标成交供应商名称：北京乙科技有限公司</p>
  <p>中标成交供应商名称：北京甲贸易有限公司</p>
  <p>合同履行期限：2027年度。</p>
</div>
</body></html>
"""


def test_parse_search():
    items, pages = ccgp.parse_search(SEARCH_HTML)
    assert pages == 2
    assert len(items) == 2
    a, b = items
    assert a.url.endswith("t20261210_10000001.htm")
    assert a.title == "某环卫中心2027年度保洁用品及公厕卫生纸采购项目中标公告"
    assert a.publish_date == dt.date(2026, 12, 10)
    assert a.buyer == "北京市某区环境卫生服务中心"
    assert a.agency == "某招标代理有限公司"
    assert a.notice_type == "中标公告"
    assert a.region == "北京"
    assert a.pinmu is None
    assert b.notice_type == "采购公告"
    assert b.region == "山东"
    assert b.pinmu == "货物/清洁用品/卫生用纸制品"


def test_search_page_with_commented_captcha_is_not_blocked():
    assert not looks_blocked(SEARCH_HTML)
    assert looks_blocked("<div>请输入验证码</div>")


def test_parse_detail():
    d = ccgp.parse_detail(DETAIL_HTML, dt.date(2026, 12, 10))
    assert d.buyer == "北京市某区环境卫生服务中心"
    assert d.buyer_address == "北京市石景山区某路8号"
    assert d.buyer_contact == "张某,010-68680000"
    assert d.region == "北京市"
    assert d.amount == Decimal("1907870.00")
    assert d.winners == ["北京甲贸易有限公司", "北京乙科技有限公司"]
    assert d.contract_end_date == dt.date(2027, 12, 31)


def test_parse_money():
    assert ccgp.parse_money("190.787 万元") == Decimal("1907870.00")
    assert ccgp.parse_money("￥1,234.5元") == Decimal("1234.50")
    assert ccgp.parse_money("详见文件") is None
    assert ccgp.parse_money("￥0.000000 万元") is None


def test_parse_contract_end():
    pub = dt.date(2026, 12, 10)
    assert ccgp.parse_contract_end("合同履行期限：自合同签订之日起至2027年6月30日", pub) == dt.date(2027, 6, 30)
    assert ccgp.parse_contract_end("服务期限：自合同签订之日起12个月", pub) == dt.date(2027, 12, 10)
    assert ccgp.parse_contract_end("服务期：1年（合同签订后）", pub) == dt.date(2027, 12, 10)
    assert ccgp.parse_contract_end("没有期限信息", pub) is None


def test_parse_deadline():
    text = "并于2026年12月21日14点30分（北京时间）前提交响应文件"
    assert ccgp.parse_deadline(text) == dt.datetime(2026, 12, 21, 14, 30)


def test_notice_ref_and_types():
    assert ccgp.notice_ref("http://www.ccgp.gov.cn/a/t20261210_10000001.htm") == "t20261210_10000001"
    assert ccgp.normalize_notice_type("竞争性磋商公告") == "采购公告"
    assert ccgp.normalize_notice_type("成交公告") == "成交公告"
    assert ccgp.normalize_notice_type("终止公告") == "终止公告"


def test_classify_buyer():
    assert ccgp.classify_buyer("北京市朝阳区某社区卫生服务中心") == "medical"
    assert ccgp.classify_buyer("北京市某区环境卫生服务中心") == "gov"
    assert ccgp.classify_buyer("北京某大学") == "school"
    assert ccgp.classify_buyer("北京市某养老照料中心") == "eldercare"


def test_matched_keywords():
    assert ccgp.matched_keywords("公厕卫生纸及大盘纸、擦手纸采购") == ["卫生纸", "大盘纸", "擦手纸"]
