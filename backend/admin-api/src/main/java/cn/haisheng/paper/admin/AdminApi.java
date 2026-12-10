package cn.haisheng.paper.admin;

import cn.haisheng.paper.common.Models.*;
import cn.haisheng.paper.store.PaperStore;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;
import java.util.*;
import java.security.Principal;
import org.springframework.security.web.csrf.CsrfToken;

@RestController
@RequestMapping("/api/admin")
public class AdminApi {
    private final PaperStore store;
    public AdminApi(PaperStore store) { this.store = store; }

    @GetMapping("/site/guides")
    List<GuideEntry> guides() { return store.guides(false); }

    @PostMapping("/site/guides")
    void guide(@Valid @RequestBody GuideEntry entry) { store.saveGuide(entry); }

    @GetMapping("/token")
    Map<String,String> token(CsrfToken token) { return Map.of("token",token.getToken()); }

    @GetMapping("/site/contact")
    Contact contact() { return store.contact(); }

    @PostMapping("/site/contact")
    void publish(@Valid @RequestBody Contact contact) { store.publish(contact); }

    @GetMapping("/inquiries")
    List<Map<String,Object>> list(@RequestParam(defaultValue="false") boolean due) { return store.list(due); }

    @GetMapping("/inquiries/{id}")
    Map<String,Object> inquiry(@PathVariable UUID id) { return store.detail(id.toString()); }

    @GetMapping("/customers")
    List<Map<String,Object>> customers() { return store.customers(); }

    @GetMapping("/customers/{id}")
    Map<String,Object> customer(@PathVariable long id) { return store.customer(id); }

    @PostMapping("/customers/{id}/notes")
    void note(@PathVariable long id,@Valid @RequestBody Note note,Principal agent) { store.addNote(id,note,agent.getName()); }

    @PostMapping("/inquiries/{id}/followups")
    void follow(@PathVariable UUID id,@Valid @RequestBody Follow follow,Principal agent) { store.follow(id.toString(),follow,agent.getName()); }
}
