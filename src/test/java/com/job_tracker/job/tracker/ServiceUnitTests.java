package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.security.JwtService;
import com.job_tracker.job.tracker.security.LegacyPasswordMigrationRunner;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.ExpiredJwtException;
import io.jsonwebtoken.JwtException;
import org.junit.jupiter.api.Test;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

class ServiceUnitTests {

    @Test
    void jwtServiceGeneratesVerifiesAndDetectsExpiredOrTamperedTokens() {
        JwtService jwtService = new JwtService("unit-test-secret-with-at-least-32-characters-001", 60_000L);
        LoginUser user = new LoginUser();
        user.setId(42L);
        user.setEmail("dev@example.com");
        user.setRole("USER");

        String token = jwtService.generateToken(user);
        Claims claims = jwtService.parseClaims(token);
        assertThat(claims.getSubject()).isEqualTo("dev@example.com");
        assertThat(claims.get("uid", Long.class)).isEqualTo(42L);

        String tampered = token.substring(0, token.length() - 2) + "xx";
        assertThatThrownBy(() -> jwtService.parseClaims(tampered))
                .isInstanceOf(JwtException.class);

        String expired = jwtService.generateToken(user, -1000L);
        assertThatThrownBy(() -> jwtService.parseClaims(expired))
                .isInstanceOf(ExpiredJwtException.class);
    }

    @Test
    void legacyPasswordMigrationRunnerHashesPlaintextAndGoogleMarkersWithoutDeletingUsers() {
        LoginRepository repo = mock(LoginRepository.class);
        BCryptPasswordEncoder encoder = new BCryptPasswordEncoder();

        LoginUser localPlain = new LoginUser();
        localPlain.setId(1L);
        localPlain.setEmail("plain@example.com");
        localPlain.setPassword("oldPlain123");

        LoginUser googleLegacy = new LoginUser();
        googleLegacy.setId(2L);
        googleLegacy.setEmail("google@example.com");
        googleLegacy.setPassword("google-oauth");

        LoginUser alreadyHashed = new LoginUser();
        alreadyHashed.setId(3L);
        alreadyHashed.setEmail("hashed@example.com");
        String existingHash = encoder.encode("AlreadyHashed123");
        alreadyHashed.setPassword(existingHash);

        when(repo.findAll()).thenReturn(List.of(localPlain, googleLegacy, alreadyHashed));

        LegacyPasswordMigrationRunner runner = new LegacyPasswordMigrationRunner(repo, encoder);
        runner.run(new DefaultApplicationArguments());

        assertThat(localPlain.getPassword()).startsWith("$2");
        assertThat(encoder.matches("oldPlain123", localPlain.getPassword())).isTrue();

        assertThat(googleLegacy.getAuthProvider()).isEqualTo(AuthProvider.GOOGLE);
        assertThat(googleLegacy.getPassword()).startsWith("$2");
        assertThat(googleLegacy.getPassword()).isNotEqualTo("google-oauth");

        assertThat(alreadyHashed.getPassword()).isEqualTo(existingHash);
        verify(repo, times(2)).save(any(LoginUser.class));
    }
}
