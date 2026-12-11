package com.job_tracker.job.tracker.security;

import com.job_tracker.job.tracker.AuthProvider;
import com.job_tracker.job.tracker.LoginRepository;
import com.job_tracker.job.tracker.LoginUser;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Component
public class LegacyPasswordMigrationRunner implements ApplicationRunner {

    private final LoginRepository loginRepository;
    private final PasswordEncoder passwordEncoder;

    public LegacyPasswordMigrationRunner(LoginRepository loginRepository, PasswordEncoder passwordEncoder) {
        this.loginRepository = loginRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        for (LoginUser user : loginRepository.findAll()) {
            String raw = user.getPassword();
            if (raw == null || isBcryptHash(raw)) {
                continue;
            }
            if ("google-oauth".equals(raw)) {
                user.setAuthProvider(AuthProvider.GOOGLE);
                user.setPassword(passwordEncoder.encode(UUID.randomUUID().toString()));
            } else {
                user.setPassword(passwordEncoder.encode(raw));
            }
            loginRepository.save(user);
        }
    }

    private boolean isBcryptHash(String value) {
        return value.startsWith("$2a$") || value.startsWith("$2b$") || value.startsWith("$2y$");
    }
}
