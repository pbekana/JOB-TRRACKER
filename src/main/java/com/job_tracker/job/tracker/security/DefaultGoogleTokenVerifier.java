package com.job_tracker.job.tracker.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.job_tracker.job.tracker.exception.BadRequestException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Set;

@Component
public class DefaultGoogleTokenVerifier implements GoogleTokenVerifier {

    private static final Set<String> VALID_ISSUERS = Set.of(
            "https://accounts.google.com",
            "accounts.google.com"
    );

    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final String expectedClientId;

    public DefaultGoogleTokenVerifier(
            ObjectMapper objectMapper,
            @Value("${app.google.client-id:}") String expectedClientId
    ) {
        this.objectMapper = objectMapper;
        this.expectedClientId = expectedClientId == null ? "" : expectedClientId.trim();
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Override
    public VerifiedGoogleUser verify(String idToken) {
        if (idToken == null || idToken.isBlank()) {
            throw new BadRequestException("Google ID token is required.");
        }
        if (expectedClientId.isEmpty()) {
            throw new BadRequestException("Google Sign-In is not configured on the server (app.google.client-id).");
        }

        String encoded = URLEncoder.encode(idToken.trim(), StandardCharsets.UTF_8);
        URI uri = URI.create("https://oauth2.googleapis.com/tokeninfo?id_token=" + encoded);

        HttpRequest req = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        try {
            HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
            if (resp.statusCode() != 200) {
                throw new BadCredentialsException("Invalid Google ID token.");
            }
            JsonNode json = objectMapper.readTree(resp.body());
            String aud = json.path("aud").asText("");
            String iss = json.path("iss").asText("");
            String email = json.path("email").asText("").trim().toLowerCase();
            boolean emailVerified = "true".equalsIgnoreCase(json.path("email_verified").asText("false"));
            long exp = json.path("exp").asLong(0);
            String sub = json.path("sub").asText("");

            if (!expectedClientId.equals(aud) || !VALID_ISSUERS.contains(iss) || !emailVerified || email.isEmpty()) {
                throw new BadCredentialsException("Google ID token verification failed.");
            }
            if (exp <= Instant.now().getEpochSecond()) {
                throw new BadCredentialsException("Google ID token has expired.");
            }
            return new VerifiedGoogleUser(email, sub);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new BadCredentialsException("Google ID token verification interrupted.");
        } catch (IOException ex) {
            throw new BadCredentialsException("Unable to verify Google ID token.");
        }
    }
}
