package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.AuthProvider;
import com.job_tracker.job.tracker.LoginUser;

import java.time.Instant;

public record UserResponse(
        Long id,
        String email,
        AuthProvider authProvider,
        String role,
        Instant createdAt
) {
    public static UserResponse from(LoginUser user) {
        return new UserResponse(
                user.getId(),
                user.getEmail(),
                user.getAuthProvider(),
                user.getRole(),
                user.getCreatedAt()
        );
    }
}
