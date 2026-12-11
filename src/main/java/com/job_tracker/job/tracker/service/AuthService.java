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

import java.util.UUID;

@Service
public class AuthService {

    private final LoginRepository loginRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final GoogleTokenVerifier googleTokenVerifier;
    private final CurrentUserService currentUserService;
    private final FileStorageService fileStorageService;

    public AuthService(
            LoginRepository loginRepository,
            PasswordEncoder passwordEncoder,
            JwtService jwtService,
            GoogleTokenVerifier googleTokenVerifier,
            CurrentUserService currentUserService,
            FileStorageService fileStorageService
    ) {
        this.loginRepository = loginRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.googleTokenVerifier = googleTokenVerifier;
        this.currentUserService = currentUserService;
        this.fileStorageService = fileStorageService;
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

    @Transactional
    public AuthResponse googleLogin(GoogleLoginRequest request) {
        GoogleTokenVerifier.VerifiedGoogleUser verified = googleTokenVerifier.verify(request.idToken());
        String email = normalizeEmail(verified.email());

        LoginUser user = loginRepository.findByEmailIgnoreCase(email)
                .orElseGet(() -> {
                    LoginUser created = new LoginUser();
                    created.setEmail(email);
                    created.setPassword(passwordEncoder.encode(UUID.randomUUID().toString()));
                    created.setAuthProvider(AuthProvider.GOOGLE);
                    created.setRole("USER");
                    return loginRepository.save(created);
                });

        return issueAuthResponse(user);
    }

    @Transactional(readOnly = true)
    public UserResponse getCurrentUser() {
        return UserResponse.from(currentUserService.requireCurrentUser());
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
