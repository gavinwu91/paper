package cn.shuanghai.erp.auth;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.password.Pbkdf2PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.web.filter.OncePerRequestFilter;

@Configuration
@EnableWebSecurity
class SecurityConfiguration {
    private static final Logger log = LoggerFactory.getLogger(SecurityConfiguration.class);
    private static final String LOGIN = "/api/auth/login";
    private static final String SIGNED_IN_AT = SecurityConfiguration.class.getName() + ".signedInAt";
    private static final Duration MAX_SESSION = Duration.ofHours(12);

    @Bean
    PasswordEncoder passwordEncoder() {
        return new Pbkdf2PasswordEncoder("", 16, 600_000, Pbkdf2PasswordEncoder.SecretKeyFactoryAlgorithm.PBKDF2WithHmacSHA256);
    }

    @Bean
    ApplicationRunner bootstrapAccount(Accounts accounts, @Value("${erp.auth.bootstrap-user}") String username,
                                       @Value("${erp.auth.bootstrap-password}") String password) {
        return args -> accounts.bootstrap(username, password);
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http, Accounts accounts, PasswordEncoder encoder) throws Exception {
        var provider = new DaoAuthenticationProvider(accounts);
        provider.setPasswordEncoder(encoder);
        var limits = new AttemptLimits();
        return http.authenticationProvider(provider)
                .requestCache(AbstractHttpConfigurer::disable)
                .sessionManagement(session -> session.sessionFixation(fixation -> fixation.changeSessionId()))
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint((request, response, error) -> error(response, 401, "UNAUTHENTICATED", "请先登录"))
                        .accessDeniedHandler((request, response, denied) -> {
                            if (denied instanceof CsrfException) error(response, 403, "CSRF", "操作凭据已失效，请重试");
                            else error(response, 403, "FORBIDDEN", "当前账号没有执行此操作的权限");
                        }))
                .authorizeHttpRequests(auth -> auth
                        .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/auth/csrf").permitAll()
                        .requestMatchers(HttpMethod.POST, LOGIN).permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/auth/session").authenticated()
                        .requestMatchers(HttpMethod.POST, "/api/auth/password").authenticated()
                        .requestMatchers("/api/auth/accounts", "/api/auth/accounts/**").hasAuthority(Accounts.MANAGE_ACCOUNTS)
                        .requestMatchers("/api/**").hasAuthority(Accounts.ERP_ACCESS)
                        .anyRequest().denyAll())
                .formLogin(form -> form.loginPage(LOGIN).loginProcessingUrl(LOGIN)
                        .successHandler((request, response, authentication) -> {
                            request.getSession().setAttribute(SIGNED_IN_AT, Instant.now());
                            limits.clearAccount(authentication.getName());
                            log.info("ERP login succeeded username={} source={}", authentication.getName(), request.getRemoteAddr());
                            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
                        })
                        .failureHandler((request, response, failure) -> {
                            log.info("ERP login rejected username={} source={}", Accounts.normalize(request.getParameter("username")), request.getRemoteAddr());
                            if (failure instanceof org.springframework.security.authentication.AuthenticationServiceException) {
                                error(response, 503, "AUTH_UNAVAILABLE", "登录服务暂不可用，请稍后重试");
                            } else {
                                error(response, 401, "BAD_CREDENTIALS", "账号或密码不正确，或账号不可用");
                            }
                        }))
                .logout(logout -> logout.logoutUrl("/api/auth/logout").deleteCookies("ERPSESSION")
                        .logoutSuccessHandler((request, response, authentication) -> {
                            if (authentication != null) log.info("ERP logout username={}", authentication.getName());
                            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
                        }))
                .addFilterAfter(new SessionValidityFilter(accounts), SecurityContextHolderFilter.class)
                .addFilterBefore(new AttemptFilter(limits), UsernamePasswordAuthenticationFilter.class)
                .build();
    }

    private static void error(HttpServletResponse response, int status, String code, String message) throws IOException {
        response.setStatus(status);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/json");
        response.getWriter().write("{\"code\":\"" + code + "\",\"message\":\"" + message + "\"}");
    }

    private static final class SessionValidityFilter extends OncePerRequestFilter {
        private final Accounts accounts;

        SessionValidityFilter(Accounts accounts) { this.accounts = accounts; }

        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                throws IOException, ServletException {
            var authentication = SecurityContextHolder.getContext().getAuthentication();
            if (authentication != null && authentication.getPrincipal() instanceof Accounts.Principal principal) {
                HttpSession session = request.getSession(false);
                Object started = session == null ? null : session.getAttribute(SIGNED_IN_AT);
                if (!(started instanceof Instant time) || !time.plus(MAX_SESSION).isAfter(Instant.now()) || !accounts.isCurrent(principal)) {
                    new SecurityContextLogoutHandler().logout(request, response, authentication);
                }
            }
            chain.doFilter(request, response);
        }
    }

    private static final class AttemptFilter extends OncePerRequestFilter {
        private static final PathPatternRequestMatcher LOGIN_REQUEST = PathPatternRequestMatcher.withDefaults().matcher(HttpMethod.POST, LOGIN);
        private static final PathPatternRequestMatcher PASSWORD_REQUEST = PathPatternRequestMatcher.withDefaults().matcher(HttpMethod.POST, "/api/auth/password");
        private final AttemptLimits limits;

        AttemptFilter(AttemptLimits limits) { this.limits = limits; }

        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                throws IOException, ServletException {
            {
                boolean login = LOGIN_REQUEST.matches(request);
                var authentication = SecurityContextHolder.getContext().getAuthentication();
                boolean changingPassword = authentication != null && PASSWORD_REQUEST.matches(request);
                if (login || changingPassword) {
                    String account = login ? Accounts.normalize(request.getParameter("username")) : authentication.getName();
                    if (!limits.allow(request.getRemoteAddr(), account)) {
                        response.setHeader("Retry-After", "300");
                        error(response, 429, "RATE_LIMIT", "尝试次数过多，请稍后再试");
                        return;
                    }
                    if (login && (account.isEmpty() || !Accounts.validPasswordLength(request.getParameter("password")))) {
                        error(response, 401, "BAD_CREDENTIALS", "账号或密码不正确，或账号不可用");
                        return;
                    }
                }
            }
            chain.doFilter(request, response);
        }
    }

    private static final class AttemptLimits {
        private static final long WINDOW = Duration.ofMinutes(5).toMillis();
        private static final int CAPACITY = 10_000;
        private record Counter(long expiresAt, int attempts) {}
        private final Map<String, Counter> sources = new HashMap<>();
        private final Map<String, Counter> accounts = new HashMap<>();
        private long sweepAt;

        synchronized boolean allow(String address, String account) {
            long now = System.currentTimeMillis();
            if (sweepAt <= now) {
                sources.values().removeIf(counter -> counter.expiresAt() <= now);
                accounts.values().removeIf(counter -> counter.expiresAt() <= now);
                sweepAt = now + 60_000;
            }
            return consume(sources, address, now, 60)
                    && (account.isEmpty() || consume(accounts, account, now, 10));
        }

        synchronized void clearAccount(String account) { accounts.remove(account); }

        private static boolean consume(Map<String, Counter> counters, String key, long now, int limit) {
            Counter counter = counters.get(key);
            if (counter == null && counters.size() >= CAPACITY) return false;
            if (counter == null || counter.expiresAt() <= now) counter = new Counter(now + WINDOW, 0);
            if (counter.attempts() >= limit) return false;
            counters.put(key, new Counter(counter.expiresAt(), counter.attempts() + 1));
            return true;
        }
    }
}
