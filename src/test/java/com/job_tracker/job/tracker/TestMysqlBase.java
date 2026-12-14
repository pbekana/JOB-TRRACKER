package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.security.GoogleTokenVerifier;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

@SpringBootTest
@AutoConfigureMockMvc
@Import(TestMysqlBase.TestGoogleConfig.class)
public abstract class TestMysqlBase {

    private static final Path TEST_UPLOAD_DIR;

    static {
        try {
            TEST_UPLOAD_DIR = Files.createTempDirectory("job-tracker-test-uploads-");
            TEST_UPLOAD_DIR.toFile().deleteOnExit();
        } catch (IOException e) {
            throw new IllegalStateException("Cannot create temp upload directory for tests", e);
        }
    }

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        Properties props = loadLocalProperties();
        String user = System.getenv("TEST_DB_USER") != null
                ? System.getenv("TEST_DB_USER")
                : props.getProperty("spring.datasource.username", "");
        String pass = System.getenv("TEST_DB_PASS") != null
                ? System.getenv("TEST_DB_PASS")
                : props.getProperty("spring.datasource.password", "");

        registry.add("spring.datasource.url",
                () -> "jdbc:mysql://localhost:3306/job_app_test?useSSL=false&serverTimezone=UTC");
        registry.add("spring.datasource.username", () -> user);
        registry.add("spring.datasource.password", () -> pass);
        registry.add("spring.jpa.hibernate.ddl-auto", () -> "validate");
        registry.add("spring.jpa.open-in-view", () -> "false");
        registry.add("spring.flyway.enabled", () -> "true");
        registry.add("spring.flyway.baseline-on-migrate", () -> "true");
        registry.add("spring.flyway.baseline-version", () -> "1");
        registry.add("upload.dir", () -> TEST_UPLOAD_DIR.toString());
        registry.add("app.jwt.secret", () -> "test-only-signing-secret-at-least-32-bytes-long-12345");
        registry.add("app.jwt.expiration-ms", () -> "3600000");
        registry.add("app.cors.allowed-origins", () -> "http://localhost:8080,http://127.0.0.1:8080");
        registry.add("app.upload.max-document-bytes", () -> "1048576"); // 1 MB in tests for fast oversized checks
        registry.add("app.upload.max-image-bytes", () -> "524288"); // 512 KB in tests
        registry.add("spring.servlet.multipart.max-file-size", () -> "1MB");
        registry.add("spring.servlet.multipart.max-request-size", () -> "2MB");
    }

    private static Properties loadLocalProperties() {
        Properties props = new Properties();
        Path localProps = Path.of("src/main/resources/application.properties");
        if (Files.exists(localProps)) {
            try (var reader = Files.newBufferedReader(localProps)) {
                props.load(reader);
            } catch (IOException ignored) {
            }
        }
        return props;
    }

    @TestConfiguration
    static class TestGoogleConfig {
        @Bean
        @Primary
        GoogleTokenVerifier testGoogleTokenVerifier() {
            return idToken -> {
                if ("valid-google-token-alice".equals(idToken)) {
                    return new GoogleTokenVerifier.VerifiedGoogleUser("google.alice@example.com", "sub-alice-1");
                }
                throw new BadCredentialsException("Invalid Google ID token.");
            };
        }
    }
}
