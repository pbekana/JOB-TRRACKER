package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.dto.*;
import com.job_tracker.job.tracker.security.JwtAuthenticationFilter;
import com.job_tracker.job.tracker.service.AuthService;
import jakarta.validation.Valid;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.Duration;
import java.util.Map;

@RestController
public class LoginController {

    private final AuthService authService;

    public LoginController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping({"/api/auth/register", "/signup"})
    public ResponseEntity<AuthResponse> register(@Valid @RequestBody RegisterRequest request) {
        AuthResponse response = authService.register(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .header(HttpHeaders.SET_COOKIE, buildAuthCookie(response.token(), response.expiresInMs()).toString())
                .body(response);
    }

    @PostMapping({"/api/auth/login", "/login"})
    public ResponseEntity<AuthResponse> login(@Valid @RequestBody LoginRequest request) {
        AuthResponse response = authService.login(request);
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, buildAuthCookie(response.token(), response.expiresInMs()).toString())
                .body(response);
    }

    @PostMapping({"/api/auth/google", "/google-login"})
    public ResponseEntity<AuthResponse> googleLogin(@Valid @RequestBody GoogleLoginRequest request) {
        AuthResponse response = authService.googleLogin(request);
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, buildAuthCookie(response.token(), response.expiresInMs()).toString())
                .body(response);
    }

    @PostMapping("/api/auth/logout")
    public ResponseEntity<Map<String, String>> logout() {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, clearAuthCookie().toString())
                .body(Map.of("message", "Logged out successfully"));
    }

    @GetMapping("/api/auth/me")
    public ResponseEntity<UserResponse> currentUser() {
        return ResponseEntity.ok(authService.getCurrentUser());
    }

    @RequestMapping(value = "/api/auth/preferences", method = {RequestMethod.PUT, RequestMethod.PATCH})
    public ResponseEntity<UserResponse> updatePreferences(@Valid @RequestBody UserPreferencesRequest request) {
        return ResponseEntity.ok(authService.updatePreferences(request));
    }

    @PutMapping("/api/auth/password")
    public ResponseEntity<Map<String, String>> changePassword(@Valid @RequestBody PasswordChangeRequest request) {
        authService.changePassword(request);
        return ResponseEntity.ok(Map.of("message", "Password updated"));
    }

    @DeleteMapping("/api/auth/account")
    public ResponseEntity<Map<String, String>> deleteAccount() {
        authService.deleteCurrentAccount();
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, clearAuthCookie().toString())
                .body(Map.of("message", "Account deleted"));
    }

    private ResponseCookie buildAuthCookie(String token, long maxAgeMs) {
        return ResponseCookie.from(JwtAuthenticationFilter.AUTH_COOKIE_NAME, token)
                .httpOnly(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ofMillis(Math.max(1000L, maxAgeMs)))
                .build();
    }

    private ResponseCookie clearAuthCookie() {
        return ResponseCookie.from(JwtAuthenticationFilter.AUTH_COOKIE_NAME, "")
                .httpOnly(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(0)
                .build();
    }
}
