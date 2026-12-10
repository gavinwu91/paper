package cn.haisheng.paper;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@SpringBootApplication
public class Paper {
    public static void main(String[] args) { SpringApplication.run(Paper.class, args); }

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(a -> a.requestMatchers(org.springframework.http.HttpMethod.POST, "/api/inquiries").permitAll()
                    .requestMatchers(org.springframework.http.HttpMethod.GET, "/api/public/contact", "/api/public/guides").permitAll()
                    .requestMatchers("/error").permitAll().anyRequest().authenticated())
                .csrf(c -> c.ignoringRequestMatchers("/api/inquiries"))
                .exceptionHandling(e -> e.defaultAuthenticationEntryPointFor(
                        new org.springframework.security.web.authentication.HttpStatusEntryPoint(org.springframework.http.HttpStatus.UNAUTHORIZED),
                        request -> request.getRequestURI().startsWith("/api/admin/")))
                .formLogin(f -> f.defaultSuccessUrl("/admin/", true))
                .logout(Customizer.withDefaults()).build();
    }
}
