package cn.shuanghai.erp.inventory;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public final class InventoryModels {
    private InventoryModels() {}

    public enum PartnerKind { CUSTOMER, SUPPLIER }
    public enum OrderKind { PURCHASE, SALE }
    public enum Unit { BASE, CASE }

    public enum Warehouse {
        SHARED("共用库存", null),
        HAISHENG("海盛鼎铭库存", "haisheng"),
        HAIZHILIAN("海之恋库存", "haizhilian");

        public final String label;
        private final String owner;

        Warehouse(String label, String owner) {
            this.label = label;
            this.owner = owner;
        }

        public String ownerCode() {
            return owner;
        }

        public boolean accepts(String entityCode) {
            return owner == null || owner.equals(entityCode);
        }
    }

    public record PartnerInput(String name, String contact, String phone, String address, Boolean active) {}
    public record Partner(long id, PartnerKind kind, String name, String contact, String phone,
                          String address, boolean active) {}

    public record ProductInput(String sku, String name, String spec, String baseUnit, Integer caseUnits,
                               Boolean active, String defaultPurchasePrice) {}
    public record Product(long id, String sku, String name, String spec, String baseUnit, int caseUnits,
                          boolean active, BigDecimal defaultPurchasePrice) {}

    public record LineInput(Long productId, Unit unit, Integer quantity, BigDecimal unitPrice) {}
    public record OrderInput(UUID requestId, OrderKind kind, String entityCode, Warehouse warehouse,
                             Long partnerId, String note, List<LineInput> lines) {}

    public record Line(long productId, String sku, String name, String spec, String unitLabel,
                       String baseUnit, int caseUnits, int quantity, long baseQuantity, BigDecimal unitPrice) {
        public BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public record Order(long id, OrderKind kind, String entityCode, String entityName, Warehouse warehouse,
                        long partnerId, String partnerName, BigDecimal total, String note, Instant createdAt,
                        Instant voidedAt) {}
    public record OrderDetail(Order order, List<Line> lines) {}
    public record Stock(Warehouse warehouse, long productId, String sku, String name, String spec,
                        String baseUnit, int caseUnits, long quantity, Map<String, Long> shippedByEntity) {}
    public record StockMovement(long orderId, OrderKind kind, String entityName, String partnerName,
                                String baseUnit, long quantityChange, Instant createdAt, Instant voidedAt) {}
}
