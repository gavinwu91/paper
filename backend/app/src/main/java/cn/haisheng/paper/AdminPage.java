package cn.haisheng.paper;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

/** 管理端页面打包在 jar 的 static/admin 下，访问 /admin 时转到它的 index.html。 */
@Controller
class AdminPage {
    @GetMapping({"/admin", "/admin/"})
    String index() { return "forward:/admin/index.html"; }

    @GetMapping("/")
    String root() { return "redirect:/admin/"; }
}
