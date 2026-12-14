package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.AuthProvider;
import com.job_tracker.job.tracker.LoginRepository;
import com.job_tracker.job.tracker.LoginUser;
import com.job_tracker.job.tracker.dto.*;
import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.exception.ConflictException;
import com.job_tracker.job.tracker.security.GoogleTokenVerifier;
import com.job_tracker.job.tracker.security.JwtService;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.Locale;
import java.util.UUID;

@Service
public class AuthService {

    private final LoginRepository loginRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final GoogleTokenVerifier googleTokenVerifier;
    private final CurrentUserService currentUserService;
    private final FileStorageService fileStorageService;
    private final TransactionTemplate transactionTemplate;

    public AuthService(
            LoginRepository loginRepository,
            PasswordEncoder passwordEncoder,
            JwtService jwtService,
            GoogleTokenVerifier googleTokenVerifier,
            CurrentUserService currentUserService,
            FileStorageService fileStorageService,
            TransactionTemplate transactionTemplate
    ) {
        this.loginRepository = loginRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.googleTokenVerifier = googleTokenVerifier;
        this.currentUserService = currentUserService;
        this.fileStorageService = fileStorageService;
        this.transactionTemplate = transactionTemplate;
    }

    @Transactional
    public AuthResponse register(RegisterRequest request) {
        String email = normalizeEmail(request.email());
        if (loginRepository.existsByEmailIgnoreCase(email)) {
            throw new ConflictException("An account with this email already exists.");
        }

        LoginUser user = new LoginUser();
        user.setEmail(email);
        user.setPassword(passwordEncoder.encode(request.password()));
        user.setAuthProvider(AuthProvider.LOCAL);
        user.setRole("USER");

        LoginUser saved = loginRepository.save(user);
        return issueAuthResponse(saved);
    }

    @Transactional(readOnly = true)
    public AuthResponse login(LoginRequest request) {
        String email = normalizeEmail(request.email());
        LoginUser user = loginRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new BadCredentialsException("Invalid email or password."));

        if (!passwordEncoder.matches(request.password(), user.getPassword())) {
            throw new BadCredentialsException("Invalid email or password.");
        }

        return issueAuthResponse(user);
    }

    public AuthResponse googleLogin(GoogleLoginRequest request) {
        GoogleTokenVerifier.VerifiedGoogleUser verified = googleTokenVerifier.verify(request.idToken());
        String email = normalizeEmail(verified.email());

        LoginUser user = transactionTemplate.execute(status ->
                loginRepository.findByEmailIgnoreCase(email)
                        .orElseGet(() -> {
                            LoginUser created = new LoginUser();
                            created.setEmail(email);
                            created.setPassword(passwordEncoder.encode(UUID.randomUUID().toString()));
                            created.setAuthProvider(AuthProvider.GOOGLE);
                            created.setRole("USER");
                            return loginRepository.save(created);
                        })
        );

        return issueAuthResponse(user);
    }

    @Transactional(readOnly = true)
    public UserResponse getCurrentUser() {
        return UserResponse.from(currentUserService.requireCurrentUser());
    }

    @Transactional
    public UserResponse updatePreferences(UserPreferencesRequest request) {
        LoginUser user = currentUserService.requireCurrentUser();
        if (request.preferredLanguage() != null && !request.preferredLanguage().isBlank()) {
            String lang = request.preferredLanguage().trim().toLowerCase(Locale.ROOT);
            if (!lang.equals("en") && !lang.equals("es")) {
                throw new BadRequestException("Unsupported language. Supported values are 'en' and 'es'.");
            }
            user.setPreferredLanguage(lang);
        }
        if (request.timezone() != null && !request.timezone().isBlank()) {
            String rawTz = request.timezone().trim();
            try {
                ZoneId zone = ZoneId.of(rawTz);
                user.setTimezone(zone.getId());
            } catch (DateTimeException ex) {
                throw new BadRequestException("Invalid timezone identifier.");
            }
        }
        return UserResponse.from(loginRepository.save(user));
    }

    @Transactional
    public void changePassword(PasswordChangeRequest request) {
        LoginUser user = currentUserService.requireCurrentUser();
        if (user.getAuthProvider() == AuthProvider.LOCAL) {
            if (request.currentPassword() == null || request.currentPassword().isBlank()) {
                throw new BadRequestException("Current password is required.");
            }
            if (!passwordEncoder.matches(request.currentPassword(), user.getPassword())) {
                throw new BadCredentialsException("Current password is incorrect.");
            }
        }
        user.setPassword(passwordEncoder.encode(request.newPassword()));
        loginRepository.save(user);
    }

    @Transactional
    public void deleteCurrentAccount() {
        LoginUser user = currentUserService.requireCurrentUser();
        fileStorageService.deleteAllFilesForOwner(user.getId());
        loginRepository.delete(user);
    }

    private AuthResponse issueAuthResponse(LoginUser user) {
        String token = jwtService.generateToken(user);
        return new AuthResponse(token, "Bearer", jwtService.getExpirationMs(), UserResponse.from(user));
    }

    private String normalizeEmail(String email) {
        return email == null ? "" : email.trim().toLowerCase();
    }
}
