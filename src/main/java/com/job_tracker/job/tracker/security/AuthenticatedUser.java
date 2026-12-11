package com.job_tracker.job.tracker.security;

import com.job_tracker.job.tracker.LoginUser;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

import java.util.Collection;
import java.util.List;

public class AuthenticatedUser implements UserDetails {

    private final Long id;
    private final String email;
    private final String password;
    private final List<GrantedAuthority> authorities;

    public AuthenticatedUser(LoginUser user) {
        this.id = user.getId();
        this.email = user.getEmail();
        this.password = user.getPassword();
        String roleName = (user.getRole() == null || user.getRole().isBlank()) ? "USER" : user.getRole().trim().toUpperCase();
        this.authorities = List.of(new SimpleGrantedAuthority("ROLE_" + roleName));
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public String getUsername() {
        return email;
    }
}
