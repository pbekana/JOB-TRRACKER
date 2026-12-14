package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.LoginRepository;
import com.job_tracker.job.tracker.LoginUser;
import com.job_tracker.job.tracker.security.AuthenticatedUser;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
public class CurrentUserService {

    private final LoginRepository loginRepository;

    public CurrentUserService(LoginRepository loginRepository) {
        this.loginRepository = loginRepository;
    }

    public Long requireCurrentUserId() {
        return requirePrincipal().getId();
    }

    public LoginUser requireCurrentUser() {
        AuthenticatedUser principal = requirePrincipal();
        return loginRepository.findById(principal.getId())
                .orElseThrow(() -> new BadCredentialsException("Authenticated user not found."));
    }

    private AuthenticatedUser requirePrincipal() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || !(authentication.getPrincipal() instanceof AuthenticatedUser principal)) {
            throw new BadCredentialsException("Authentication is required.");
        }
        return principal;
    }
}
