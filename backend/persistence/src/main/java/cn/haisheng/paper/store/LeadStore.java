package cn.haisheng.paper.store;

import cn.haisheng.paper.common.Models.Activity;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** 线索池：collector 采集入库的 sales_lead 及其联系方式、来源、招投标、跟进记录。 */
@Repository
public class LeadStore {
    private final JdbcTemplate db;
    public LeadStore(JdbcTemplate db) { this.db = db; }

    /** 与 PaperStore 一致：列名统一大写，保持 API 字段稳定。 */
    private List<Map<String,Object>> rows(String sql, Object... args) {
        return db.queryForList(sql,args).stream().map(row -> {
            Map<String,Object> result = new LinkedHashMap<>();
            row.forEach((key,value) -> result.put(key.toUpperCase(Locale.ROOT),value));
            return result;
        }).toList();
    }

    public record Filter(String category, String district, Integer minScore, String q, Boolean hasPhone, String status) {}

    private String where(Filter f, List<Object> args) {
        var sql = new StringBuilder(" WHERE 1=1");
        if (f.category() != null && !f.category().isBlank()) {
            var cats = f.category().split(",");
            sql.append(" AND category IN (").append(String.join(",", Collections.nCopies(cats.length, "?"))).append(")");
            args.addAll(Arrays.asList(cats));
        }
        if (f.district() != null && !f.district().isBlank()) { sql.append(" AND district=?"); args.add(f.district()); }
        if (f.minScore() != null) { sql.append(" AND score>=?"); args.add(f.minScore()); }
        if (Boolean.TRUE.equals(f.hasPhone())) sql.append(" AND phone IS NOT NULL");
        if (f.status() != null && !f.status().isBlank()) { sql.append(" AND status=?"); args.add(f.status()); }
        if (f.q() != null && !f.q().isBlank()) {
            sql.append(" AND (name LIKE ? OR address LIKE ? OR phone LIKE ? OR brand LIKE ?)");
            var like = "%" + f.q().strip() + "%";
            args.addAll(List.of(like, like, like, like));
        }
        return sql.toString();
    }

    /** 地图点位，紧凑数组：[id, lng, lat, category, score, 有座机 0/1, status]。 */
    public List<Object[]> points(Filter f) {
        var args = new ArrayList<Object>();
        var sql = "SELECT id,lng,lat,category,score,phone IS NOT NULL AS p,status FROM sales_lead"
                + where(f, args) + " AND lng IS NOT NULL AND lat IS NOT NULL";
        return db.query(sql, (r,n) -> new Object[]{r.getLong(1), r.getDouble(2), r.getDouble(3),
                r.getString(4), r.getInt(5), r.getInt(6), r.getString(7)}, args.toArray());
    }

    public Map<String,Object> list(Filter f, int page, int size) {
        var args = new ArrayList<Object>();
        var where = where(f, args);
        var total = db.queryForObject("SELECT COUNT(*) FROM sales_lead" + where, Long.class, args.toArray());
        args.add(size);
        args.add((long) Math.max(page - 1, 0) * size);
        var items = rows("SELECT id,name,brand,category,sub_category,district,address,phone,chain_size,score,status,lng,lat "
                + "FROM sales_lead" + where + " ORDER BY score DESC, id LIMIT ? OFFSET ?", args.toArray());
        return Map.of("total", total, "items", items);
    }

    public Map<String,Object> detail(long id) {
        var lead = rows("SELECT id,parent_id,name,brand,category,sub_category,district,address,lng,lat,phone,website,"
                + "credit_code,chain_size,scale_note,score,status,customer_id,verified_at,created_at,updated_at "
                + "FROM sales_lead WHERE id=?", id);
        if (lead.isEmpty()) throw new NoSuchElementException();
        var l = lead.getFirst();
        var result = new LinkedHashMap<String,Object>();
        result.put("lead", l);
        result.put("contacts", rows("SELECT id,contact_type,contact_value,purpose,is_personal,source_url,verified,do_not_contact "
                + "FROM lead_contact WHERE lead_id=? ORDER BY is_personal, FIELD(contact_type,'phone','email','website','mobile'), id", id));
        result.put("sources", rows("SELECT source,source_ref,url,fetched_at FROM lead_source WHERE lead_id=? ORDER BY fetched_at DESC", id));
        result.put("tenders", rows("SELECT id,url,title,notice_type,budget,amount,winner,publish_date,contract_end_date "
                + "FROM tender_notice WHERE lead_id=? ORDER BY publish_date DESC", id));
        result.put("activities", rows("SELECT a.id,a.channel,a.result,a.note,a.next_date,a.created_at,u.display_name AS agent "
                + "FROM lead_activity a JOIN sys_user u ON u.id=a.user_id WHERE a.lead_id=? ORDER BY a.id DESC", id));
        result.put("managedBy", rows("SELECT p.id,p.name,p.brand,p.phone,p.score,r.method,r.confidence,r.distance_m,r.verified "
                + "FROM lead_relation r JOIN sales_lead p ON p.id=r.from_lead_id WHERE r.to_lead_id=? AND r.relation='manages' "
                + "ORDER BY r.confidence DESC", id));
        result.put("manages", rows("SELECT o.id,o.name,o.district,o.score,r.method,r.confidence,r.distance_m,r.verified "
                + "FROM lead_relation r JOIN sales_lead o ON o.id=r.to_lead_id WHERE r.from_lead_id=? AND r.relation='manages' "
                + "ORDER BY o.score DESC", id));
        result.put("brandStores", l.get("BRAND") == null ? List.of() : rows(
                "SELECT id,name,district,score FROM sales_lead WHERE brand=? AND id<>? ORDER BY score DESC LIMIT 20", l.get("BRAND"), id));
        return result;
    }

    /** 周边线索（拜访路线用）：按评分排序，同分按距离。 */
    public List<Map<String,Object>> nearby(double lng, double lat, int radius, int minScore, long excludeId, int limit) {
        double dLat = radius / 111000.0, dLng = radius / (111000.0 * Math.cos(Math.toRadians(lat)));
        return rows("SELECT id,name,category,district,address,phone,score,status,lng,lat,"
                + "ROUND(ST_Distance_Sphere(POINT(lng,lat),POINT(?,?))) AS dist FROM sales_lead "
                + "WHERE lat BETWEEN ? AND ? AND lng BETWEEN ? AND ? AND id<>? AND score>=? AND status NOT IN ('勿扰','无效') "
                + "HAVING dist<=? ORDER BY score DESC, dist LIMIT ?",
                lng, lat, lat - dLat, lat + dLat, lng - dLng, lng + dLng, excludeId, minScore, radius, limit);
    }

    /** 后台登录名对应的 sys_user（没有就建一条不可登录的记录，供跟进记录关联）。 */
    private long userId(String username) {
        db.update("INSERT IGNORE INTO sys_user(username,password_hash,display_name,role) VALUES (?, '!', ?, 'ADMIN')", username, username);
        return db.queryForObject("SELECT id FROM sys_user WHERE username=?", Long.class, username);
    }

    @Transactional
    public void addActivity(long leadId, Activity a, String username) {
        var status = db.queryForList("SELECT status FROM sales_lead WHERE id=?", String.class, leadId);
        if (status.isEmpty()) throw new NoSuchElementException();
        db.update("INSERT INTO lead_activity(lead_id,user_id,channel,result,note,next_date) VALUES (?,?,?,?,?,?)",
                leadId, userId(username), a.channel(), a.result(), a.note(), a.nextDate());
        var next = switch (a.result()) {
            case "要求勿扰" -> "勿扰";
            case "无需求" -> "无效";
            case "有意向" -> "跟进中";
            default -> "新线索".equals(status.getFirst()) ? "跟进中" : status.getFirst();
        };
        db.update("UPDATE sales_lead SET status=?, verified_at=CURRENT_DATE" + ("勿扰".equals(next) ? ", score=0" : "") + " WHERE id=?", next, leadId);
        if ("勿扰".equals(next)) db.update("UPDATE lead_contact SET do_not_contact=TRUE WHERE lead_id=?", leadId);
    }

    public Map<String,Object> stats() {
        var result = new LinkedHashMap<String,Object>();
        result.put("totals", rows("""
            SELECT COUNT(*) AS total, SUM(phone IS NOT NULL) AS with_phone, SUM(score>=60) AS high,
                   SUM(status<>'新线索') AS touched, SUM(status='跟进中') AS following,
                   SUM(status='已转客户' OR customer_id IS NOT NULL) AS converted, SUM(status='勿扰') AS dnc,
                   SUM(chain_size>=3) AS chain_stores
            FROM sales_lead""").getFirst());
        result.put("contacted", db.queryForObject("SELECT COUNT(DISTINCT lead_id) FROM lead_activity", Long.class));
        result.put("intent", db.queryForObject("SELECT COUNT(DISTINCT lead_id) FROM lead_activity WHERE result='有意向'", Long.class));
        result.put("byDistrict", rows("SELECT COALESCE(district,'未知') AS district, category, COUNT(*) AS n, "
                + "SUM(phone IS NOT NULL) AS phones FROM sales_lead GROUP BY 1,2 ORDER BY 1"));
        result.put("scoreBuckets", rows("SELECT LEAST(FLOOR(score/10)*10,90) AS bucket, COUNT(*) AS n FROM sales_lead GROUP BY 1 ORDER BY 1"));
        result.put("brands", rows("SELECT brand, MAX(category) AS category, COUNT(*) AS n, SUM(phone IS NOT NULL) AS phones, "
                + "ROUND(AVG(score)) AS avg_score FROM sales_lead WHERE brand IS NOT NULL AND brand<>'' "
                + "GROUP BY brand HAVING n>=3 ORDER BY n DESC LIMIT 20"));
        result.put("sources", rows("SELECT source, COUNT(DISTINCT lead_id) AS n FROM lead_source GROUP BY source ORDER BY n DESC"));
        result.put("tenders", rows("SELECT COUNT(*) AS n, COUNT(DISTINCT lead_id) AS buyers, SUM(budget) AS budget, "
                + "SUM(amount) AS amount FROM tender_notice").getFirst());
        return result;
    }

    /** 关系图：连锁品牌 → 所在区，采购单位 → 中标供应商（同行）。 */
    public Map<String,Object> graph(int brandLimit) {
        var nodes = new LinkedHashMap<String,Map<String,Object>>();
        var links = new ArrayList<Map<String,Object>>();
        for (var r : rows("SELECT brand, MAX(category) AS category, COUNT(*) AS n FROM sales_lead "
                + "WHERE brand IS NOT NULL AND brand<>'' GROUP BY brand HAVING n>=5 ORDER BY n DESC LIMIT ?", brandLimit)) {
            var brand = "brand:" + r.get("BRAND");
            nodes.put(brand, node(brand, (String) r.get("BRAND"), "brand", ((Number) r.get("N")).intValue(), (String) r.get("CATEGORY")));
            for (var d : rows("SELECT COALESCE(district,'未知') AS district, COUNT(*) AS n FROM sales_lead WHERE brand=? GROUP BY 1", r.get("BRAND"))) {
                var district = "district:" + d.get("DISTRICT");
                nodes.computeIfAbsent(district, k -> node(k, (String) d.get("DISTRICT"), "district", 0, null));
                nodes.get(district).merge("value", ((Number) d.get("N")).intValue(), (a, b) -> (int) a + (int) b);
                links.add(Map.of("source", brand, "target", district, "value", d.get("N")));
            }
        }
        for (var t : rows("SELECT buyer, lead_id, winner, COALESCE(amount,budget,0) AS money FROM tender_notice "
                + "WHERE buyer IS NOT NULL")) {
            var buyer = "buyer:" + t.get("BUYER");
            var money = ((Number) t.get("MONEY")).doubleValue();
            var b = nodes.computeIfAbsent(buyer, k -> node(k, (String) t.get("BUYER"), "buyer", 0, null));
            b.put("leadId", t.get("LEAD_ID"));
            b.merge("value", (int) Math.round(money / 10000), (x, y) -> (int) x + (int) y);
            var winner = (String) t.get("WINNER");
            if (winner == null || winner.isBlank()) continue;
            for (var w : winner.split(",")) {
                var supplier = "supplier:" + w.strip();
                nodes.computeIfAbsent(supplier, k -> node(k, w.strip(), "supplier", 0, null));
                links.add(Map.of("source", buyer, "target", supplier, "value", Math.round(money / 10000)));
            }
        }
        return Map.of("nodes", nodes.values(), "links", links);
    }

    /** 按编号批量取名称等摘要（地图上的点位只带编号）。 */
    public List<Map<String,Object>> brief(List<Long> ids) {
        return byIds("SELECT id,name,category,district,phone,score,status FROM sales_lead WHERE id IN (%s)",
                ids.stream().limit(200).map(Object.class::cast).toList());
    }

    /** 物业网络：物业品牌 → 物业服务处 → 写字楼。按覆盖楼宇数取前 limit 个品牌。 */
    public Map<String,Object> propertyNetwork(int limit, double minConfidence) {
        var brands = rows("""
            SELECT p.brand, COUNT(DISTINCT p.id) AS sites, COUNT(DISTINCT r.to_lead_id) AS buildings,
                   COUNT(DISTINCT CASE WHEN p.phone IS NOT NULL THEN p.id END) AS sites_with_phone,
                   MAX(p.score) AS best_score
            FROM lead_relation r JOIN sales_lead p ON p.id=r.from_lead_id
            WHERE r.relation='manages' AND r.confidence>=?
            GROUP BY p.brand ORDER BY buildings DESC, sites DESC LIMIT ?""", minConfidence, limit);
        if (brands.isEmpty()) return Map.of("brands", brands, "sites", List.of(), "buildings", List.of(), "edges", List.of(), "totals", totals(minConfidence));
        var names = brands.stream().map(b -> b.get("BRAND")).toList();
        var in = String.join(",", Collections.nCopies(names.size(), "?"));
        var args = new ArrayList<Object>(); args.add(minConfidence); args.addAll(names);
        var edges = rows("SELECT r.from_lead_id AS site_id, r.to_lead_id AS building_id, r.method, r.confidence, r.distance_m "
                + "FROM lead_relation r JOIN sales_lead p ON p.id=r.from_lead_id "
                + "WHERE r.relation='manages' AND r.confidence>=? AND p.brand IN (" + in + ")", args.toArray());
        var siteIds = edges.stream().map(e -> e.get("SITE_ID")).distinct().toList();
        var buildingIds = edges.stream().map(e -> e.get("BUILDING_ID")).distinct().toList();
        return Map.of("brands", brands,
                "sites", byIds("SELECT id,name,brand,address,phone,score,district FROM sales_lead WHERE id IN (%s)", siteIds),
                "buildings", byIds("SELECT id,name,address,district,phone,score,lng,lat FROM sales_lead WHERE id IN (%s)", buildingIds),
                "edges", edges, "totals", totals(minConfidence));
    }

    private Map<String,Object> totals(double minConfidence) {
        return rows("SELECT COUNT(DISTINCT r.from_lead_id) AS sites, COUNT(DISTINCT r.to_lead_id) AS buildings, "
                + "(SELECT COUNT(*) FROM sales_lead WHERE category='office') AS offices "
                + "FROM lead_relation r WHERE r.relation='manages' AND r.confidence>=?", minConfidence).getFirst();
    }

    private List<Map<String,Object>> byIds(String sql, List<Object> ids) {
        if (ids.isEmpty()) return List.of();
        return rows(sql.formatted(String.join(",", Collections.nCopies(ids.size(), "?"))), ids.toArray());
    }

    private static Map<String,Object> node(String id, String name, String kind, int value, String category) {
        var n = new LinkedHashMap<String,Object>();
        n.put("id", id); n.put("name", name); n.put("kind", kind); n.put("value", value);
        if (category != null) n.put("category", category);
        return n;
    }
}
