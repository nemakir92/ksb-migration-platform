package {{PACKAGE}}.config;

import java.util.ArrayList;
import java.util.List;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Security baseline. Every /api endpoint needs an authenticated user; roles come from the Mendix user roles.
 * Development uses HTTP Basic with the users in app.security.dev-users; production sign-in (SAML/OIDC, as
 * KSB_Login does today) replaces the user source, not the rules.
 */
@Configuration
@EnableMethodSecurity
@EnableConfigurationProperties(SecurityConfig.DevUsers.class)
public class SecurityConfig {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf.disable()) // stateless API; re-enable if cookie sessions are introduced
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health", "/v3/api-docs/**", "/swagger-ui/**", "/swagger-ui.html").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService users(DevUsers dev, PasswordEncoder encoder) {
        List<UserDetails> list = new ArrayList<>();
        for (DevUsers.DevUser u : dev.getDevUsers()) {
            list.add(User.withUsername(u.getUsername()).password(encoder.encode(u.getPassword()))
                .roles(u.getRoles().toArray(String[]::new)).build());
        }
        return new InMemoryUserDetailsManager(list);
    }

    @ConfigurationProperties(prefix = "app.security")
    public static class DevUsers {
        private List<DevUser> devUsers = new ArrayList<>();
        public List<DevUser> getDevUsers() { return devUsers; }
        public void setDevUsers(List<DevUser> devUsers) { this.devUsers = devUsers; }

        public static class DevUser {
            private String username;
            private String password;
            private List<String> roles = new ArrayList<>();
            public String getUsername() { return username; }
            public void setUsername(String username) { this.username = username; }
            public String getPassword() { return password; }
            public void setPassword(String password) { this.password = password; }
            public List<String> getRoles() { return roles; }
            public void setRoles(List<String> roles) { this.roles = roles; }
        }
    }
}
