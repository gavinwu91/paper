package cn.shuanghai.erp.organization;

import java.util.List;

public record BillingEntity(String code, String name, String registrationLabel) {
    private static final List<BillingEntity> ENTITIES = List.of(
            new BillingEntity("haisheng", "海盛鼎铭商贸有限公司", "一般纳税人"),
            new BillingEntity("haizhilian", "海之恋日用百货销售中心", "个体户")
    );

    public static List<BillingEntity> all() {
        return ENTITIES;
    }
}
