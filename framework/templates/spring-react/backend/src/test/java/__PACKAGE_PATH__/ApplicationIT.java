package {{PACKAGE}};

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

/** Starts the whole app against a real PostgreSQL in Docker; skipped when Docker isn't available. */
@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class ApplicationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void migrationsRunAndContextStarts() {
        assertThat(jdbc.queryForObject("SELECT value FROM app_info WHERE key = 'migrated_from'", String.class))
            .startsWith("Mendix");
    }
}
