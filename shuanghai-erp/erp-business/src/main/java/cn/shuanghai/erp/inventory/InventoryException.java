package cn.shuanghai.erp.inventory;

public final class InventoryException extends RuntimeException {
    public enum Kind { INVALID, NOT_FOUND, CONFLICT }

    public final Kind kind;

    private InventoryException(Kind kind, String message) {
        super(message);
        this.kind = kind;
    }

    public static InventoryException invalid(String message) {
        return new InventoryException(Kind.INVALID, message);
    }

    public static InventoryException missing(String message) {
        return new InventoryException(Kind.NOT_FOUND, message);
    }

    public static InventoryException conflict(String message) {
        return new InventoryException(Kind.CONFLICT, message);
    }
}
