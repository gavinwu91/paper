package cn.shuanghai.erp.organization;

import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BillingEntityController {
    @GetMapping("/api/billing-entities")
    public List<BillingEntity> list() {
        return BillingEntity.all();
    }
}
