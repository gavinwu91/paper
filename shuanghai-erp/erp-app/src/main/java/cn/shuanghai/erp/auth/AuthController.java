package cn.shuanghai.erp.auth;

import java.util.List;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/auth")
class AuthController {
    record PasswordChange(String currentPassword, String newPassword) {}
    record EmployeeInput(String username, String temporaryPassword) {}
    record PasswordReset(String temporaryPassword) {}
    record StatusUpdate(Boolean enabled) {}

    private final Accounts accounts;

    AuthController(Accounts accounts) { this.accounts = accounts; }

    @GetMapping("/csrf")
    Map<String, String> csrf(CsrfToken token) {
        return Map.of("headerName", token.getHeaderName(), "token", token.getToken());
    }

    @GetMapping("/session")
    Accounts.AccountView session(@AuthenticationPrincipal Accounts.Principal principal) {
        return principal.account();
    }

    @PostMapping("/password")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void changePassword(@AuthenticationPrincipal Accounts.Principal principal, @RequestBody PasswordChange input,
                        HttpServletRequest request, HttpServletResponse response) {
        accounts.changePassword(principal, input.currentPassword(), input.newPassword());
        new SecurityContextLogoutHandler().logout(request, response, SecurityContextHolder.getContext().getAuthentication());
    }

    @GetMapping("/accounts")
    List<Accounts.AccountView> employees() {
        return accounts.list();
    }

    @PostMapping("/accounts")
    @ResponseStatus(HttpStatus.CREATED)
    Accounts.AccountView create(@AuthenticationPrincipal Accounts.Principal actor, @RequestBody EmployeeInput input) {
        return accounts.createEmployee(input.username(), input.temporaryPassword(), actor.getUsername());
    }

    @PutMapping("/accounts/{username}/status")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void status(@AuthenticationPrincipal Accounts.Principal actor, @PathVariable String username, @RequestBody StatusUpdate input) {
        if (input.enabled() == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "请选择账号状态");
        accounts.setEmployeeEnabled(username, input.enabled(), actor.getUsername());
    }

    @PostMapping("/accounts/{username}/reset-password")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void reset(@AuthenticationPrincipal Accounts.Principal actor, @PathVariable String username, @RequestBody PasswordReset input) {
        accounts.resetEmployee(username, input.temporaryPassword(), actor.getUsername());
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> statusError(ResponseStatusException ex) {
        return ResponseEntity.status(ex.getStatusCode()).body(Map.of("message", ex.getReason()));
    }
}
