package cn.shuanghai.erp.inventory;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

import cn.shuanghai.erp.organization.BillingEntity;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import static cn.shuanghai.erp.inventory.InventoryDatabase.insert;
import static cn.shuanghai.erp.inventory.InventoryDatabase.text;
import static cn.shuanghai.erp.inventory.InventoryModels.*;

@Service
public class StockService {
    private static final BigDecimal MAX_UNIT_PRICE = new BigDecimal("9999999999.99");
    private static final BigDecimal MAX_TOTAL = new BigDecimal("999999999999.99");

    private static final RowMapper<Order> ORDER = (rs, row) -> {
        Timestamp voided = rs.getTimestamp("voided_at");
        return new Order(rs.getLong("id"), OrderKind.valueOf(rs.getString("kind")), rs.getString("entity_code"),
                rs.getString("entity_name"), Warehouse.valueOf(rs.getString("warehouse")), rs.getLong("partner_id"),
                rs.getString("partner_name"), rs.getBigDecimal("total"), rs.getString("note"),
                rs.getTimestamp("created_at").toInstant(), voided == null ? null : voided.toInstant());
    };
    private static final RowMapper<Line> LINE = (rs, row) -> new Line(rs.getLong("product_id"), rs.getString("sku"),
            rs.getString("product_name"), rs.getString("spec"), rs.getString("unit_label"), rs.getString("base_unit"),
            rs.getInt("case_units"), rs.getInt("quantity"), rs.getLong("base_quantity"), rs.getBigDecimal("unit_price"));

    private final JdbcTemplate jdbc;
    private final CatalogService catalog;
    private final TransactionTemplate transactions;

    public StockService(JdbcTemplate jdbc, CatalogService catalog, PlatformTransactionManager manager) {
        this.jdbc = jdbc;
        this.catalog = catalog;
        this.transactions = new TransactionTemplate(manager);
    }

    public List<Stock> stock(Warehouse warehouse) {
        return jdbc.query("""
                SELECT p.*, COALESCE(s.quantity, 0) AS quantity, shipped.entity_code, shipped.shipped_quantity
                FROM erp_product p LEFT JOIN erp_stock s ON s.product_id = p.id AND s.warehouse = ?
                LEFT JOIN (
                    SELECT l.product_id, o.entity_code, SUM(l.base_quantity) AS shipped_quantity
                    FROM erp_stock_order o JOIN erp_stock_order_line l ON l.order_id = o.id
                    WHERE o.warehouse = ? AND o.kind = 'SALE' AND o.voided_at IS NULL
                    GROUP BY l.product_id, o.entity_code
                ) shipped ON shipped.product_id = p.id
                WHERE p.active = TRUE OR s.product_id IS NOT NULL
                ORDER BY p.sku, p.id
                """, rs -> {
            Map<Long, Stock> stocks = new LinkedHashMap<>();
            while (rs.next()) {
                long productId = rs.getLong("id");
                Stock stock = stocks.get(productId);
                if (stock == null) {
                    stock = new Stock(warehouse, productId, rs.getString("sku"), rs.getString("name"),
                            rs.getString("spec"), rs.getString("base_unit"), rs.getInt("case_units"),
                            rs.getLong("quantity"), new HashMap<>());
                    stocks.put(productId, stock);
                }
                String entity = rs.getString("entity_code");
                if (entity != null) {
                    stock.shippedByEntity().put(entity, rs.getLong("shipped_quantity"));
                }
            }
            return List.copyOf(stocks.values());
        }, warehouse.name(), warehouse.name());
    }

    public List<StockMovement> movements(Warehouse warehouse, long productId, Long beforeId) {
        return jdbc.query("""
                SELECT o.id, o.kind, o.entity_name, o.partner_name, o.created_at, o.voided_at,
                       MAX(l.base_unit) AS base_unit, SUM(l.base_quantity) AS quantity
                FROM erp_stock_order_line l JOIN erp_stock_order o ON o.id = l.order_id
                WHERE l.product_id = ? AND o.warehouse = ? AND o.id < ?
                GROUP BY o.id, o.kind, o.entity_name, o.partner_name, o.created_at, o.voided_at
                ORDER BY o.id DESC LIMIT 100
                """, (rs, row) -> {
            OrderKind kind = OrderKind.valueOf(rs.getString("kind"));
            long quantity = rs.getLong("quantity");
            Timestamp voided = rs.getTimestamp("voided_at");
            return new StockMovement(rs.getLong("id"), kind, rs.getString("entity_name"), rs.getString("partner_name"),
                    rs.getString("base_unit"), kind == OrderKind.PURCHASE ? quantity : -quantity,
                    rs.getTimestamp("created_at").toInstant(), voided == null ? null : voided.toInstant());
        }, productId, warehouse.name(), beforeId == null ? Long.MAX_VALUE : beforeId);
    }

    public List<Order> orders(OrderKind kind, Long beforeId) {
        return jdbc.query("""
                SELECT * FROM erp_stock_order WHERE kind = ? AND id < ? ORDER BY id DESC LIMIT 100
                """, ORDER, kind.name(), beforeId == null ? Long.MAX_VALUE : beforeId);
    }

    public OrderDetail detail(long id) {
        return new OrderDetail(findOrder(id, false), lines(id));
    }

    public OrderDetail create(OrderInput input) {
        validateOrder(input);
        String requestId = input.requestId().toString();
        String note = text(input.note(), "备注", 255, false);
        String hash = fingerprint(input, note);
        OrderDetail existing = existingRequest(requestId, hash);
        if (existing != null) {
            return existing;
        }

        try {
            return Objects.requireNonNull(transactions.execute(status -> post(input, note, hash)));
        } catch (DuplicateKeyException duplicate) {
            existing = existingRequest(requestId, hash);
            if (existing == null) {
                throw duplicate;
            }
            return existing;
        }
    }

    private OrderDetail post(OrderInput input, String note, String hash) {
        BillingEntity billing = BillingEntity.all().stream().filter(entity -> entity.code().equals(input.entityCode()))
                .findFirst().orElseThrow(() -> InventoryException.invalid("请选择有效的开单主体"));
        if (input.warehouse() != Warehouse.SHARED) {
            throw InventoryException.invalid("新单据请使用共用库存");
        }
        PartnerKind partnerKind = input.kind() == OrderKind.PURCHASE ? PartnerKind.SUPPLIER : PartnerKind.CUSTOMER;
        Partner partner = catalog.lockPartner(partnerKind, input.partnerId());
        if (!partner.active()) {
            throw InventoryException.conflict("这个往来单位已停用");
        }

        Map<Long, Product> products = new HashMap<>();
        input.lines().stream().map(LineInput::productId).distinct().sorted()
                .forEach(id -> products.put(id, catalog.lockProduct(id)));
        List<Line> lines = new ArrayList<>();
        for (LineInput entry : input.lines()) {
            Product product = products.get(entry.productId());
            if (!product.active()) {
                throw InventoryException.conflict(product.name() + "已停用");
            }
            boolean byCase = entry.unit() == Unit.CASE;
            if (byCase && product.caseUnits() == 0) {
                throw InventoryException.invalid(product.name() + "未配置箱规");
            }
            lines.add(new Line(product.id(), product.sku(), product.name(), product.spec(),
                    byCase ? "箱" : product.baseUnit(), product.baseUnit(), product.caseUnits(), entry.quantity(),
                    (long) entry.quantity() * (byCase ? product.caseUnits() : 1),
                    entry.unitPrice().setScale(2, RoundingMode.UNNECESSARY)));
        }

        BigDecimal total = lines.stream().map(Line::amount).reduce(BigDecimal.ZERO, BigDecimal::add);
        if (total.compareTo(MAX_TOTAL) > 0) {
            throw InventoryException.invalid("单据金额超过系统上限");
        }
        long id = insert(jdbc, """
                INSERT INTO erp_stock_order (request_id, request_hash, kind, entity_code, entity_name,
                                             warehouse, partner_id, partner_name, total, note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, input.requestId().toString(), hash, input.kind().name(), billing.code(), billing.name(),
                input.warehouse().name(), partner.id(), partner.name(), total, note);

        for (int index = 0; index < lines.size(); index++) {
            Line line = lines.get(index);
            jdbc.update("""
                    INSERT INTO erp_stock_order_line (order_id, line_no, product_id, sku, product_name, spec,
                                                      unit_label, base_unit, case_units, quantity, base_quantity, unit_price)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, id, index + 1, line.productId(), line.sku(), line.name(), line.spec(), line.unitLabel(),
                    line.baseUnit(), line.caseUnits(), line.quantity(), line.baseQuantity(), line.unitPrice());
        }
        applyStock(input.warehouse(), lines, input.kind() == OrderKind.PURCHASE ? 1 : -1);
        return new OrderDetail(findOrder(id, false), lines);
    }

    @Transactional
    public OrderDetail voidOrder(long id) {
        Order order = findOrder(id, true);
        List<Line> lines = lines(id);
        if (order.voidedAt() == null) {
            lines.stream().map(Line::productId).distinct().sorted().forEach(catalog::lockProduct);
            applyStock(order.warehouse(), lines, order.kind() == OrderKind.PURCHASE ? -1 : 1);
            jdbc.update("UPDATE erp_stock_order SET voided_at = CURRENT_TIMESTAMP(6) WHERE id = ?", id);
            order = findOrder(id, true);
        }
        return new OrderDetail(order, lines);
    }

    private void applyStock(Warehouse warehouse, List<Line> lines, int direction) {
        Map<Long, Long> quantities = new TreeMap<>();
        Map<Long, String> names = new HashMap<>();
        for (Line line : lines) {
            quantities.merge(line.productId(), line.baseQuantity(), Long::sum);
            names.put(line.productId(), line.name());
        }
        for (var entry : quantities.entrySet()) {
            long productId = entry.getKey();
            jdbc.update("""
                    INSERT INTO erp_stock (warehouse, product_id, quantity) VALUES (?, ?, 0)
                    ON DUPLICATE KEY UPDATE quantity = quantity
                    """, warehouse.name(), productId);
            long current = Objects.requireNonNull(jdbc.queryForObject(
                    "SELECT quantity FROM erp_stock WHERE warehouse = ? AND product_id = ? FOR UPDATE",
                    Long.class, warehouse.name(), productId));
            long next = Math.addExact(current, direction * entry.getValue());
            if (next < 0) {
                throw InventoryException.conflict(names.get(productId) + "库存不足，当前库存 " + current + " 个基本单位");
            }
            jdbc.update("UPDATE erp_stock SET quantity = ? WHERE warehouse = ? AND product_id = ?",
                    next, warehouse.name(), productId);
        }
    }

    private Order findOrder(long id, boolean lock) {
        String sql = "SELECT * FROM erp_stock_order WHERE id = ?" + (lock ? " FOR UPDATE" : "");
        return jdbc.query(sql, ORDER, id).stream().findFirst()
                .orElseThrow(() -> InventoryException.missing("单据不存在"));
    }

    private List<Line> lines(long id) {
        return jdbc.query("SELECT * FROM erp_stock_order_line WHERE order_id = ? ORDER BY line_no", LINE, id);
    }

    private OrderDetail existingRequest(String requestId, String hash) {
        var rows = jdbc.query("""
                SELECT id, request_hash FROM erp_stock_order WHERE request_id = ?
                """, (rs, row) -> Map.entry(rs.getLong("id"), rs.getString("request_hash")), requestId);
        if (rows.isEmpty()) {
            return null;
        }
        var row = rows.getFirst();
        if (!row.getValue().equals(hash)) {
            throw InventoryException.conflict("该提交编号已用于另一张单据，请重新开单");
        }
        return detail(row.getKey());
    }

    private static void validateOrder(OrderInput input) {
        if (input.requestId() == null || input.kind() == null || input.entityCode() == null
                || input.warehouse() == null || input.partnerId() == null || input.partnerId() < 1) {
            throw InventoryException.invalid("请填写单据类型、开单主体、库存和往来单位");
        }
        if (input.lines() == null || input.lines().isEmpty() || input.lines().size() > 100) {
            throw InventoryException.invalid("每张单据须填写 1 到 100 行商品");
        }
        for (LineInput line : input.lines()) {
            if (line == null || line.productId() == null || line.productId() < 1 || line.unit() == null
                    || line.quantity() == null || line.quantity() < 1 || line.quantity() > 1_000_000) {
                throw InventoryException.invalid("请填写商品、单位和有效整数数量（1 到 1,000,000）");
            }
            BigDecimal price = line.unitPrice();
            if (price == null || price.signum() < 0 || price.compareTo(MAX_UNIT_PRICE) > 0
                    || price.stripTrailingZeros().scale() > 2) {
                throw InventoryException.invalid("单价须为两位小数以内的非负金额");
            }
        }
    }

    private static String fingerprint(OrderInput input, String note) {
        StringBuilder parts = new StringBuilder();
        parts.append(input.kind()).append('|').append(input.entityCode().length()).append(':').append(input.entityCode())
                .append('|').append(input.warehouse()).append('|').append(input.partnerId()).append('|').append(input.lines().size());
        for (LineInput line : input.lines()) {
            parts.append('|').append(line.productId()).append(':').append(line.unit()).append(':')
                    .append(line.quantity()).append(':').append(line.unitPrice().setScale(2, RoundingMode.UNNECESSARY));
        }
        parts.append('|').append(note);
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(parts.toString().getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
