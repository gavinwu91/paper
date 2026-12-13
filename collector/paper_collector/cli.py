"""命令行入口：python -m paper_collector <子命令>。每个命令都可重复执行。"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import db
from .config import settings


def _bbox(text: str) -> tuple[float, float, float, float]:
    parts = [float(x) for x in text.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("格式：min_lng,min_lat,max_lng,max_lat")
    return tuple(parts)


def cmd_init_db(args, s) -> None:
    executed = db.init_db(s)
    print(f"数据库 {s.db_name} 已初始化：{', '.join(executed)}")


def cmd_plan_grid(args, s) -> None:
    from .amap import job
    districts = args.district or [None]
    with db.session(s) as conn:
        for d in districts:
            for cat in args.category:
                n = job.plan(conn, s, cat, d, args.bbox, args.cell_km)
                print(f"{cat} / {d or ('bbox' if args.bbox else '北京市')}：新增 {n} 个格子")


def cmd_collect(args, s) -> None:
    from .amap import job
    with db.session(s) as conn:
        stats = job.collect(conn, s, args.category, args.limit, args.max_tasks, args.retry_failed)
    print(stats)


def cmd_import_opendata(args, s) -> None:
    from .opendata.importer import import_file
    overrides = dict(m.split("=", 1) for m in args.map or [])
    with db.session(s) as conn:
        stats = import_file(conn, Path(args.file), args.dataset, args.category, args.coord, overrides)
    print(stats)


def cmd_enrich_website(args, s) -> None:
    from .website.job import enrich
    with db.session(s) as conn:
        print(enrich(conn, s, args.limit, args.force))


def cmd_tender(args, s) -> None:
    from .tender import ccgp, job
    keywords = args.keyword or list(ccgp.KEYWORDS)
    with db.session(s) as conn:
        print(job.run(conn, s, keywords, args.time_type, args.pages, args.all_regions, args.force))


def cmd_link_property(args, s) -> None:
    from .store.relation_job import link_property
    with db.session(s) as conn:
        print(link_property(conn))


def cmd_chain(args, s) -> None:
    from .store.lead_store import LeadStore
    with db.session(s) as conn:
        store = LeadStore(conn)
        changed = store.update_chain_sizes()
        rescored = store.rescore()
    print(f"更新门店数 {changed} 条，分数变化 {rescored} 条")


def cmd_score(args, s) -> None:
    from .store.lead_store import LeadStore
    with db.session(s) as conn:
        print(f"分数变化 {LeadStore(conn).rescore()} 条")


def cmd_stats(args, s) -> None:
    from .store.task_store import TaskStore
    with db.session(s) as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT category, COALESCE(district, '未知') district, COUNT(*) n,
                   SUM(phone IS NOT NULL) with_phone, SUM(website IS NOT NULL) with_site,
                   SUM(score >= 60) high
            FROM sales_lead GROUP BY category, district ORDER BY category, n DESC""")
        rows = cur.fetchall()
        print(f"{'类别':<10}{'区县':<8}{'数量':>6}{'有座机':>8}{'有官网':>8}{'≥60分':>8}")
        for r in rows:
            print(f"{r['category']:<12}{r['district']:<8}{r['n']:>6}{int(r['with_phone']):>8}"
                  f"{int(r['with_site']):>8}{int(r['high']):>8}")
        cur.execute("SELECT COUNT(*) n, SUM(phone IS NOT NULL OR website IS NOT NULL) valid FROM sales_lead")
        t = cur.fetchone()
        print(f"\n线索合计 {t['n']}，有座机或官网 {int(t['valid'] or 0)}")
        tasks = TaskStore(conn).status_counts()
        if tasks:
            print("\n采集任务：")
            for r in tasks:
                print(f"  {r['source']} {r['category']} {r['region']} {r['status']}: {r['n']}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="paper_collector", description="北京生活用纸潜在客户采集")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="建库并执行 backend 的 schema.sql 和 crm.sql").set_defaults(func=cmd_init_db)

    g = sub.add_parser("plan-grid", help="生成高德网格采集任务")
    g.add_argument("--source", default="amap", choices=["amap"])
    g.add_argument("--category", action="append", required=True,
                   help="categories.yml 中的类别，可重复，如 --category hotel --category office")
    g.add_argument("--district", action="append", help="区县，可重复，如 --district 朝阳区")
    g.add_argument("--bbox", type=_bbox, help="自定义范围 min_lng,min_lat,max_lng,max_lat")
    g.add_argument("--cell-km", type=float, default=5.0)
    g.set_defaults(func=cmd_plan_grid)

    c = sub.add_parser("collect", help="执行待采任务，可断点续采")
    c.add_argument("--source", default="amap", choices=["amap"])
    c.add_argument("--category")
    c.add_argument("--limit", type=int, help="每日调用上限，默认取 AMAP_DAILY_LIMIT")
    c.add_argument("--max-tasks", type=int, help="本次最多处理多少个格子")
    c.add_argument("--retry-failed", action="store_true", help="同时重试失败的格子")
    c.set_defaults(func=cmd_collect)

    o = sub.add_parser("import-opendata", help="导入开放数据 CSV / Excel")
    o.add_argument("file")
    o.add_argument("--dataset", help="数据集编号，默认用文件名")
    o.add_argument("--category", default="hotel")
    o.add_argument("--coord", default="gcj02", choices=["gcj02", "wgs84", "bd09"],
                   help="文件里经纬度的坐标系，默认 gcj02。TODO(确认)")
    o.add_argument("--map", action="append", help="列映射，如 --map name=酒店名称")
    o.set_defaults(func=cmd_import_opendata)

    w = sub.add_parser("enrich-website", help="从官网补充公开联系方式")
    w.add_argument("--limit", type=int, default=50)
    w.add_argument("--force", action="store_true", help="已抓过的也重新抓")
    w.set_defaults(func=cmd_enrich_website)

    t = sub.add_parser("tender", help="检索中国政府采购网的纸品、保洁用品公告")
    t.add_argument("--keyword", action="append", help="关键词，可重复，默认用全部纸品关键词")
    t.add_argument("--time-type", type=int, default=3, choices=range(6),
                   help="0 今日 / 1 近3日 / 2 近1周 / 3 近1月（默认）/ 4 近3月 / 5 近半年")
    t.add_argument("--pages", type=int, default=5, help="每个关键词最多翻几页")
    t.add_argument("--all-regions", action="store_true", help="不限北京")
    t.add_argument("--force", action="store_true", help="已入库的公告也重新抓详情")
    t.set_defaults(func=cmd_tender)

    sub.add_parser("link-property", help="推测物业公司管理哪些写字楼，写入 lead_relation").set_defaults(func=cmd_link_property)
    sub.add_parser("chain", help="统计品牌门店数并重新打分").set_defaults(func=cmd_chain)
    sub.add_parser("score", help="重新打分").set_defaults(func=cmd_score)
    sub.add_parser("stats", help="各类别、各区的数量统计").set_defaults(func=cmd_stats)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args.func(args, settings())


if __name__ == "__main__":
    main(sys.argv[1:])
