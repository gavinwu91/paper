package cn.shuanghai.erp.inventory;

import java.math.BigDecimal;
import java.util.List;
import java.util.regex.Pattern;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import static cn.shuanghai.erp.inventory.InventoryDatabase.insert;
import static cn.shuanghai.erp.inventory.InventoryDatabase.text;
import static cn.shuanghai.erp.inventory.InventoryModels.*;

@Service
public class CatalogService {
    private static final Pattern PRICE = Pattern.compile("[0-9]{1,10}([.][0-9]{1,2})?");
    private static final String PRODUCTS = """
            SELECT p.*, price.unit_price AS default_purchase_price
            FROM erp_product p LEFT JOIN erp_product_purchase_price price ON price.product_id = p.id
            """;
    private static final RowMapper<Partner> PARTNER = (rs, row) -> new Partner(
            rs.getLong("id"), PartnerKind.valueOf(rs.getString("kind")), rs.getString("name"),
            rs.getString("contact"), rs.getString("phone"), rs.getString("address"), rs.getBoolean("active"));
    private static final RowMapper<Product> PRODUCT = (rs, row) -> new Product(
            rs.getLong("id"), rs.getString("sku"), rs.getString("name"), rs.getString("spec"),
            rs.getString("base_unit"), rs.getInt("case_units"), rs.getBoolean("active"),
            rs.getBigDecimal("default_purchase_price"));

    private final JdbcTemplate jdbc;

    public CatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Partner> partners(PartnerKind kind) {
        return jdbc.query("SELECT * FROM erp_partner WHERE kind = ? ORDER BY name, id", PARTNER, kind.name());
    }

    public List<Product> products() {
        return jdbc.query(PRODUCTS + "ORDER BY p.sku, p.id", PRODUCT);
    }

    Partner lockPartner(PartnerKind kind, long id) {
        return jdbc.query("SELECT * FROM erp_partner WHERE id = ? AND kind = ? FOR UPDATE", PARTNER, id, kind.name())
                .stream().findFirst().orElseThrow(() -> InventoryException.missing("往来单位不存在"));
    }

    Product lockProduct(long id) {
        return jdbc.query(PRODUCTS + "WHERE p.id = ? FOR UPDATE OF p", PRODUCT, id)
                .stream().findFirst().orElseThrow(() -> InventoryException.missing("商品不存在"));
    }

    @Transactional
    public Partner savePartner(PartnerKind kind, Long id, PartnerInput input) {
        String name = text(input.name(), "单位名称", 120, true);
        String contact = text(input.contact(), "联系人", 80, false);
        String phone = text(input.phone(), "联系电话", 40, false);
        String address = text(input.address(), "地址", 255, false);
        boolean active = !Boolean.FALSE.equals(input.active());

        try {
            if (id == null) {
                id = insert(jdbc, """
                        INSERT INTO erp_partner (kind, name, contact, phone, address, active)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """, kind.name(), name, contact, phone, address, active);
            } else {
                lockPartner(kind, id);
                jdbc.update("UPDATE erp_partner SET name = ?, contact = ?, phone = ?, address = ?, active = ? WHERE id = ?",
                        name, contact, phone, address, active, id);
            }
        } catch (DuplicateKeyException ex) {
            throw InventoryException.conflict("这个单位名称已存在");
        }
        return new Partner(id, kind, name, contact, phone, address, active);
    }

    @Transactional
    public Product saveProduct(Long id, ProductInput input) {
        String sku = text(input.sku(), "商品编码", 48, true);
        String name = text(input.name(), "商品名称", 120, true);
        String spec = text(input.spec(), "规格", 120, false);
        String baseUnit = text(input.baseUnit(), "基本单位", 12, true);
        int caseUnits = input.caseUnits() == null ? 0 : input.caseUnits();
        if ("箱".equals(baseUnit) && caseUnits > 0) {
            throw InventoryException.invalid("整箱商品不需要设置箱规");
        }
        if (caseUnits < 0 || caseUnits > 1_000_000) {
            throw InventoryException.invalid("每箱数量须在 0 到 1,000,000 之间，填 0 表示按基本单位销售");
        }
        boolean active = !Boolean.FALSE.equals(input.active());
        String priceText = input.defaultPurchasePrice() == null ? null : input.defaultPurchasePrice().strip();
        BigDecimal price = null;
        if (priceText != null && !priceText.isEmpty()) {
            if (!PRICE.matcher(priceText).matches()) {
                throw InventoryException.invalid("默认进货价须为非负金额，最多十位整数和两位小数");
            }
            price = new BigDecimal(priceText).setScale(2);
        }

        try {
            if (id == null) {
                id = insert(jdbc, """
                        INSERT INTO erp_product (sku, name, spec, base_unit, case_units, active)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """, sku, name, spec, baseUnit, caseUnits, active);
            } else {
                Product old = lockProduct(id);
                if (!old.baseUnit().equals(baseUnit) && hasTransactions(id)) {
                    throw InventoryException.conflict("商品已发生出入库。需要变更基本单位时，请新建商品");
                }
                jdbc.update("""
                        UPDATE erp_product SET sku = ?, name = ?, spec = ?, base_unit = ?, case_units = ?, active = ?
                        WHERE id = ?
                        """, sku, name, spec, baseUnit, caseUnits, active, id);
                if (priceText == null) {
                    price = old.defaultPurchasePrice();
                }
            }
            if (priceText != null) {
                if (price == null) {
                    jdbc.update("DELETE FROM erp_product_purchase_price WHERE product_id = ?", id);
                } else {
                    jdbc.update("""
                            INSERT INTO erp_product_purchase_price (product_id, unit_price) VALUES (?, ?)
                            ON DUPLICATE KEY UPDATE unit_price = ?
                            """, id, price, price);
                }
            }
        } catch (DuplicateKeyException ex) {
            throw InventoryException.conflict("这个商品编码已存在");
        }
        return new Product(id, sku, name, spec, baseUnit, caseUnits, active, price);
    }

    private boolean hasTransactions(long id) {
        return !jdbc.queryForList("SELECT product_id FROM erp_stock_order_line WHERE product_id = ? LIMIT 1",
                Long.class, id).isEmpty();
    }
}
