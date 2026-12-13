package cn.haisheng.paper.admin;

import cn.haisheng.paper.common.Models.Activity;
import cn.haisheng.paper.store.LeadStore;
import cn.haisheng.paper.store.LeadStore.Filter;
import jakarta.validation.Valid;
import java.security.Principal;
import java.util.*;
import org.springframework.web.bind.annotation.*;

/** 线索池、获客地图、数据洞察。 */
@RestController
@RequestMapping("/api/admin/leads")
public class LeadApi {
    private final LeadStore store;
    public LeadApi(LeadStore store) { this.store = store; }

    @GetMapping("/points")
    List<Object[]> points(Filter filter) { return store.points(filter); }

    @GetMapping
    Map<String,Object> list(Filter filter, @RequestParam(defaultValue="1") int page,
                            @RequestParam(defaultValue="50") int size) {
        return store.list(filter, page, Math.clamp(size, 1, 200));
    }

    @GetMapping("/brief")
    List<Map<String,Object>> brief(@RequestParam List<Long> ids) { return store.brief(ids); }

    @GetMapping("/{id}")
    Map<String,Object> detail(@PathVariable long id) { return store.detail(id); }

    @GetMapping("/nearby")
    List<Map<String,Object>> nearby(@RequestParam double lng, @RequestParam double lat,
                                    @RequestParam(defaultValue="2000") int radius,
                                    @RequestParam(defaultValue="40") int minScore,
                                    @RequestParam(defaultValue="0") long exclude,
                                    @RequestParam(defaultValue="15") int limit) {
        return store.nearby(lng, lat, Math.clamp(radius, 100, 20000), minScore, exclude, Math.clamp(limit, 1, 50));
    }

    @PostMapping("/{id}/activities")
    void activity(@PathVariable long id, @Valid @RequestBody Activity activity, Principal agent) {
        store.addActivity(id, activity, agent.getName());
    }

    @GetMapping("/stats")
    Map<String,Object> stats() { return store.stats(); }

    @GetMapping("/property-network")
    Map<String,Object> propertyNetwork(@RequestParam(defaultValue="40") int limit,
                                       @RequestParam(defaultValue="0.5") double minConfidence) {
        return store.propertyNetwork(Math.clamp(limit, 1, 200), minConfidence);
    }

    @GetMapping("/graph")
    Map<String,Object> graph(@RequestParam(defaultValue="15") int brands) { return store.graph(Math.clamp(brands, 1, 50)); }
}
