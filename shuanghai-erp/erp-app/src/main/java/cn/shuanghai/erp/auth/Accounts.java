package cn.shuanghai.erp.auth;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.regex.Pattern;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class Accounts implements UserDetailsService {
    static final String ERP_ACCESS = "ERP_ACCESS";
    static final String MANAGE_ACCOUNTS = "MANAGE_ACCOUNTS";
    private static final Logger log = LoggerFactory.getLogger(Accounts.class);
    private static final Pattern USERNAME = Pattern.compile("[a-z0-9][a-z0-9._-]{2,63}");

    record AccountView(String username, boolean administrator, boolean enabled, boolean mustChangePassword) {}

    static final class Principal extends User {
        private final AccountView account;
        private final long version;

        Principal(AccountView account, String hash, long version) {
            super(account.username(), hash, account.enabled(), true, true, true,
                    permissions(account).stream().map(org.springframework.security.core.authority.SimpleGrantedAuthority::new).toList());
            this.account = account;
            this.version = version;
        }

        private static List<String> permissions(AccountView account) {
            List<String> permissions = new ArrayList<>();
            if (!account.mustChangePassword()) {
                permissions.add(ERP_ACCESS);
                if (account.administrator()) permissions.add(MANAGE_ACCOUNTS);
            }
            return permissions;
        }

        AccountView account() { return account; }
        long version() { return version; }
    }

    private final JdbcTemplate jdbc;
    private final PasswordEncoder encoder;

    Accounts(JdbcTemplate jdbc, PasswordEncoder encoder) {
        this.jdbc = jdbc;
        this.encoder = encoder;
    }

    static String normalize(String input) {
        if (input == null || input.length() > 64) return "";
        String username = input.strip().toLowerCase(Locale.ROOT);
        return USERNAME.matcher(username).matches() ? username : "";
    }

    @Override
    public Principal loadUserByUsername(String input) {
        return find(normalize(input)).orElseThrow(() -> new UsernameNotFoundException("Account unavailable"));
    }

    boolean isCurrent(Principal principal) {
        return Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM erp_user_account WHERE username = ? AND enabled = TRUE
                              AND credential_version = ?)
                """, Boolean.class, principal.getUsername(), principal.version()));
    }

    List<AccountView> list() {
        return jdbc.query("SELECT * FROM erp_user_account ORDER BY administrator DESC, username",
                (rs, row) -> new AccountView(rs.getString("username"), rs.getBoolean("administrator"),
                        rs.getBoolean("enabled"), rs.getBoolean("must_change_password")));
    }

    void bootstrap(String input, String password) {
        if (Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM erp_user_account WHERE administrator = TRUE AND enabled = TRUE)
                """, Boolean.class))) return;
        if (normalize(input).isEmpty() || !validNewPassword(password)) {
            throw new IllegalStateException("Set ERP_BOOTSTRAP_USER and ERP_BOOTSTRAP_PASSWORD to initialize the ERP administrator");
        }
        try {
            insert(normalize(input), password, true);
            log.info("ERP bootstrap administrator created username={}", normalize(input));
        } catch (DuplicateKeyException ex) {
            if (find(normalize(input)).filter(p -> p.account().administrator() && p.isEnabled()).isEmpty()) throw ex;
        }
    }

    AccountView createEmployee(String input, String password, String actor) {
        String username = normalize(input);
        if (username.isEmpty()) throw badRequest("账号使用 3–64 位字母、数字、点、下划线或连字符，首位为字母或数字");
        requireNewPassword(password);
        try {
            insert(username, password, false);
        } catch (DuplicateKeyException ex) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "账号已存在");
        }
        log.info("ERP employee created actor={} username={}", actor, username);
        return new AccountView(username, false, true, true);
    }

    void setEmployeeEnabled(String username, boolean enabled, String actor) {
        Principal employee = employee(username);
        if (employee.isEnabled() == enabled) return;
        checkUpdated(jdbc.update("""
                UPDATE erp_user_account SET enabled = ?, credential_version = credential_version + 1
                WHERE username = ? AND administrator = FALSE AND credential_version = ?
                """, enabled, username, employee.version()));
        log.info("ERP employee status changed actor={} username={} enabled={}", actor, username, enabled);
    }

    void resetEmployee(String username, String password, String actor) {
        requireNewPassword(password);
        Principal employee = employee(username);
        replacePassword(employee, password, true);
        log.info("ERP employee password reset actor={} username={}", actor, username);
    }

    void changePassword(Principal principal, String currentPassword, String newPassword) {
        requireNewPassword(newPassword);
        Principal current = find(principal.getUsername()).filter(p -> p.version() == principal.version() && p.isEnabled())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "请重新登录"));
        if (!validPasswordLength(currentPassword) || !encoder.matches(currentPassword, current.getPassword())) {
            throw badRequest("当前密码不正确");
        }
        if (newPassword.equals(currentPassword)) throw badRequest("新密码须与当前密码不同");
        replacePassword(current, newPassword, false);
        log.info("ERP password changed username={}", principal.getUsername());
    }

    static boolean validPasswordLength(String password) {
        return password != null && !password.isEmpty() && password.length() <= 256
                && password.codePointCount(0, password.length()) <= 128;
    }

    private static boolean validNewPassword(String password) {
        return validPasswordLength(password) && !password.isBlank() && password.codePointCount(0, password.length()) >= 15;
    }

    private static void requireNewPassword(String password) {
        if (!validNewPassword(password)) throw badRequest("密码须为 15–128 个字符，且不能全是空白");
    }

    private Optional<Principal> find(String username) {
        if (username.isEmpty()) return Optional.empty();
        return jdbc.query("SELECT * FROM erp_user_account WHERE username = ?", (rs, row) -> new Principal(
                new AccountView(rs.getString("username"), rs.getBoolean("administrator"), rs.getBoolean("enabled"),
                        rs.getBoolean("must_change_password")), rs.getString("password_hash"),
                rs.getLong("credential_version")), username).stream().findFirst();
    }

    private Principal employee(String username) {
        return find(normalize(username)).filter(p -> !p.account().administrator())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "员工账号不存在"));
    }

    private void insert(String username, String password, boolean administrator) {
        jdbc.update("INSERT INTO erp_user_account (username, password_hash, administrator) VALUES (?, ?, ?)",
                username, encoder.encode(password), administrator);
    }

    private void replacePassword(Principal account, String password, boolean mustChange) {
        checkUpdated(jdbc.update("""
                UPDATE erp_user_account SET password_hash = ?, must_change_password = ?,
                    credential_version = credential_version + 1 WHERE username = ? AND credential_version = ?
                """, encoder.encode(password), mustChange, account.getUsername(), account.version()));
    }

    private static void checkUpdated(int count) {
        if (count != 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "账号状态已变更，请刷新后重试");
    }

    private static ResponseStatusException badRequest(String message) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, message);
    }
}
