package cn.haisheng.paper.store;

import cn.haisheng.paper.common.Models.*;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class PaperStore {
    private final JdbcTemplate db;
    public PaperStore(JdbcTemplate db) { this.db = db; }

    // Keep existing API column labels stable across JDBC drivers.
    private List<Map<String,Object>> rows(String sql, Object... args) {
        return db.queryForList(sql,args).stream().map(row -> {
            Map<String,Object> result = new LinkedHashMap<>();
            row.forEach((key,value) -> result.put(key.toUpperCase(Locale.ROOT),value));
            return result;
        }).toList();
    }

    public Contact contact() {
        return db.query("SELECT phone,email FROM site_contact WHERE id=1",
                (rs,n) -> new Contact(rs.getString(1),rs.getString(2)))
                .stream().findFirst().orElse(new Contact("", ""));
    }

    public List<GuideEntry> guides(boolean publishedOnly) {
        return db.query("SELECT slot,title,body,category,image,published FROM guide_entry " +
                (publishedOnly ? "WHERE published=TRUE " : "") + "ORDER BY slot",
                (r,n) -> new GuideEntry(r.getString(1),r.getString(2),r.getString(3),r.getString(4),r.getString(5),r.getBoolean(6)));
    }

    public void saveGuide(GuideEntry e) {
        if (e.published() && (e.title().isBlank() || e.body().isBlank() ||
                e.slot().startsWith("product-") && (e.category().isBlank() || e.image().isBlank())))
            throw new IllegalArgumentException("发布资料不完整");
        db.update("INSERT INTO guide_entry(slot,title,body,category,image,published) VALUES (?,?,?,?,?,?) " +
                "ON DUPLICATE KEY UPDATE title=?,body=?,category=?,image=?,published=?",
                e.slot(),e.title(),e.body(),e.category(),e.image(),e.published(),
                e.title(),e.body(),e.category(),e.image(),e.published());
    }

    public void publish(Contact contact) {
        db.update("INSERT INTO site_contact(id,phone,email) VALUES (1,?,?) ON DUPLICATE KEY UPDATE phone=?,email=?",
                contact.phone(),contact.email(),contact.phone(),contact.email());
    }
    @Transactional
    public Map<String,UUID> create(Request r) {
        if (r.items().stream().map(Item::product).distinct().count() != r.items().size())
            throw new IllegalArgumentException("重复品类");
        db.update("INSERT INTO customer(company,contact) VALUES (?,?) ON DUPLICATE KEY UPDATE id=id", r.company().strip(),r.contact().strip());
        var customer = db.queryForObject("SELECT id FROM customer WHERE company=? AND contact=?",Long.class,r.company().strip(),r.contact().strip());
        var prior = db.queryForList("SELECT customer_id FROM inquiry WHERE id=?",Long.class,r.id().toString());
        if (prior.isEmpty()) {
            db.update("INSERT INTO inquiry(id,customer_id,scene,district,notes,source) VALUES (?,?,?,?,?,?)",r.id().toString(),customer,r.scene(),r.district(),r.notes(),r.source());
            for (var item : r.items()) db.update("INSERT INTO item VALUES (?,?,?,?)",r.id().toString(),item.product(),item.quantity(),item.spec());
        } else if (!prior.getFirst().equals(customer)) throw new IllegalStateException("询价编号冲突");
        return Map.of("id",r.id());
    }

    public List<Map<String,Object>> list(boolean due) {
        return rows("SELECT i.*,c.company,c.contact FROM inquiry i JOIN customer c ON c.id=i.customer_id " +
            (due ? "WHERE status NOT IN ('已成交','暂缓') AND (next_date<=CURRENT_DATE OR (next_date IS NULL AND status='待联系')) " : "") +
            "ORDER BY created_at DESC");
    }

    public Map<String,Object> detail(String id) {
        var rows=rows("SELECT i.*,c.company,c.contact FROM inquiry i JOIN customer c ON c.id=i.customer_id WHERE i.id=?",id);
        if(rows.isEmpty()) throw new NoSuchElementException();
        return Map.of("inquiry",rows.getFirst(),"items",rows("SELECT * FROM item WHERE inquiry_id=?",id),
                "history",rows("SELECT * FROM followup WHERE inquiry_id=? ORDER BY id DESC",id),
                "related",rows("SELECT id,created_at,status FROM inquiry WHERE customer_id=? ORDER BY created_at DESC",rows.getFirst().get("CUSTOMER_ID")));
    }

    public List<Map<String,Object>> customers() {
        return rows("""
            SELECT c.id, c.company, c.contact, COUNT(i.id) AS inquiries,
                   MAX(i.created_at) AS last_inquiry
            FROM customer c LEFT JOIN inquiry i ON i.customer_id=c.id
            GROUP BY c.id,c.company,c.contact ORDER BY last_inquiry DESC,c.id DESC
            """);
    }

    public Map<String,Object> customer(long id) {
        var rows = rows("SELECT id,company,contact FROM customer WHERE id=?", id);
        if (rows.isEmpty()) throw new NoSuchElementException();
        return Map.of("customer", rows.getFirst(),
                "inquiries", rows("SELECT id,status,created_at,source FROM inquiry WHERE customer_id=? ORDER BY created_at DESC", id),
                "notes", rows("SELECT agent,note,created_at FROM customer_note WHERE customer_id=? ORDER BY id DESC", id));
    }


    public void addNote(long id, Note note, String agent) {
        int added = db.update("INSERT INTO customer_note(customer_id,agent,note) SELECT id,?,? FROM customer WHERE id=?",
                agent, note.note().strip(), id);
        if (added == 0) throw new NoSuchElementException();
    }

    @Transactional
    public void follow(String id,Follow f,String agent) {
        if(db.update("UPDATE inquiry SET status=?, next_date=? WHERE id=?",f.status(),f.nextDate(),id)==0)
            throw new NoSuchElementException();
        db.update("INSERT INTO followup(inquiry_id,agent,note,status,next_date) VALUES (?,?,?,?,?)",id,agent,f.note(),f.status(),f.nextDate());
    }
}
