package {{PACKAGE}}.api;

import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** The signed-in user and their roles; the frontend uses it to show only what a role may do. */
@RestController
@RequestMapping("/api")
public class MeController {

    public record Me(String username, List<String> roles) {}

    @GetMapping("/me")
    public Me me(Authentication auth) {
        List<String> roles = auth.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .map(a -> a.startsWith("ROLE_") ? a.substring(5) : a)
            .sorted()
            .toList();
        return new Me(auth.getName(), roles);
    }
}
