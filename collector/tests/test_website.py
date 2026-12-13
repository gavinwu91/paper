from paper_collector.db import split_sql
from paper_collector.website.extractor import (contact_page_links, extract_contacts, looks_blocked,
                                               normalize_site_url)

HTML = """
<html><body>
<script>var x = "fake@script.com";</script>
<p>酒店总机：010-6505 1234</p>
<p>商务合作邮箱：sales@hotel.com.cn</p>
<p>采购部 电话 010-65059999 邮件 purchase@hotel.com.cn</p>
<p>值班经理 13800138000，个人邮箱 123456@qq.com</p>
<img src="logo@2x.png">
<a href="/contact.html">联系我们</a>
<a href="https://other.com/contact">合作伙伴</a>
<a href="/about#team">关于我们</a>
<a href="/news">新闻</a>
<a href="mailto:hr@hotel.com.cn">招聘</a>
</body></html>
"""


def test_extract_contacts():
    got = {(c.contact_type, c.value): c for c in extract_contacts(HTML, "http://hotel.com.cn/")}
    assert ("email", "fake@script.com") not in got
    assert got[("phone", "01065051234")].purpose == "总机"
    assert got[("email", "sales@hotel.com.cn")].purpose == "商务合作"
    assert got[("phone", "01065059999")].purpose == "采购"
    assert got[("email", "purchase@hotel.com.cn")].purpose == "采购"
    assert got[("mobile", "13800138000")].is_personal
    assert got[("email", "123456@qq.com")].is_personal
    assert not got[("email", "sales@hotel.com.cn")].is_personal
    assert ("email", "hr@hotel.com.cn") in got
    assert all(c.source_url == "http://hotel.com.cn/" for c in got.values())


def test_contact_page_links_same_domain_only():
    links = contact_page_links(HTML, "http://hotel.com.cn/")
    assert links == ["http://hotel.com.cn/contact.html", "http://hotel.com.cn/about"]


def test_looks_blocked():
    assert looks_blocked("<html>请输入验证码</html>")
    assert not looks_blocked(HTML)


def test_normalize_site_url():
    assert normalize_site_url("www.a.com;www.b.com") == "http://www.a.com"
    assert normalize_site_url("https://a.com") == "https://a.com"
    assert normalize_site_url("") is None


def test_split_sql_ignores_comment_lines():
    sql = "-- 注释\nCREATE TABLE a (x INT COMMENT 'a -- b');\n\n-- 尾注释\nCREATE TABLE b (y INT);\n"
    assert split_sql(sql) == ["CREATE TABLE a (x INT COMMENT 'a -- b')", "CREATE TABLE b (y INT)"]
