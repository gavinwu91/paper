package cn.haisheng.paper.site;

import cn.haisheng.paper.common.Models.*;
import cn.haisheng.paper.store.PaperStore;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;
import java.util.*;

@RestController
@RequestMapping("/api")
public class WebsiteApi {
    private final PaperStore store;
    public WebsiteApi(PaperStore store) { this.store = store; }

    @GetMapping("/public/contact")
    Contact contact() { return store.contact(); }

    @GetMapping("/public/guides")
    List<GuideEntry> guides() { return store.guides(true); }

    @PostMapping("/inquiries")
    Map<String,UUID> create(@Valid @RequestBody Request request) { return store.create(request); }
}
