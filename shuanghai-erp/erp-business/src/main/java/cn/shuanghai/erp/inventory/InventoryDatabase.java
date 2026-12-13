package cn.shuanghai.erp.inventory;

import java.sql.Statement;
import java.util.Objects;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;

final class InventoryDatabase {
    private InventoryDatabase() {}

    static long insert(JdbcTemplate jdbc, String sql, Object... values) {
        var keys = new GeneratedKeyHolder();
        jdbc.update(connection -> {
            var statement = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            for (int index = 0; index < values.length; index++) {
                statement.setObject(index + 1, values[index]);
            }
            return statement;
        }, keys);
        return Objects.requireNonNull(keys.getKey()).longValue();
    }

    static String text(String value, String label, int maxLength, boolean required) {
        String normalized = value == null ? "" : value.strip();
        if (required && normalized.isEmpty()) {
            throw InventoryException.invalid(label + "不能为空");
        }
        if (normalized.codePointCount(0, normalized.length()) > maxLength) {
            throw InventoryException.invalid(label + "最多 " + maxLength + " 字");
        }
        return normalized;
    }
}
