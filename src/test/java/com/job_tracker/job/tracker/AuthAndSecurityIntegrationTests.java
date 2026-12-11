package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.job_tracker.job.tracker.security.JwtService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class AuthAndSecurityIntegrationTests extends TestMysqlBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private LoginRepository loginRepository;

    @Autowired
    private AppRepository appRepository;

    @Autowired
    private CompRepository compRepository;

    @Autowired
    private ImageRepository imageRepository;

    @Autowired
    private JwtService jwtService;

    @BeforeEach
    void cleanDb() {
        compRepository.deleteAll();
        appRepository.deleteAll();
        imageRepository.deleteAll();
        loginRepository.deleteAll();
    }

    @Test
    void registerHashesPasswordHidesPasswordInResponsesAndPreventsDuplicates() throws Exception {
        MvcResult regRes = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"Alice@Example.com\",\"password\":\"StrongPass123\"}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.token").isNotEmpty())
                .andExpect(jsonPath("$.user.email").value("alice@example.com"))
                .andExpect(jsonPath("$.user.password").doesNotExist())
                .andReturn();

        LoginUser stored = loginRepository.findByEmailIgnoreCase("alice@example.com").orElseThrow();
        assertThat(stored.getPassword()).startsWith("$2");
        assertThat(stored.getPassword()).isNotEqualTo("StrongPass123");

        String token = objectMapper.readTree(regRes.getResponse().getContentAsString()).get("token").asText();

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("alice@example.com"))
                .andExpect(jsonPath("$.password").doesNotExist());

        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"alice@example.com\",\"password\":\"StrongPass123\"}"))
                .andExpect(status().isConflict());
    }

    @Test
    void loginRejectsWrongPasswordAndGoogleVerifierEnforcesValidToken() throws Exception {
        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"bob@example.com\",\"password\":\"SecretPass123\"}"))
                .andExpect(status().isCreated());

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"bob@example.com\",\"password\":\"WrongPassword\"}"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"bob@example.com\",\"password\":\"SecretPass123\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.token").isNotEmpty());

        mockMvc.perform(post("/api/auth/google")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"idToken\":\"forged-token\"}"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(post("/api/auth/google")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"idToken\":\"valid-google-token-alice\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.user.email").value("google.alice@example.com"))
                .andExpect(jsonPath("$.user.authProvider").value("GOOGLE"));
    }

    @Test
    void rejectsUnauthorizedInvalidAndExpiredTokensAndIsolatesUserData() throws Exception {
        // Unauthenticated requests to protected endpoints must fail with 401
        mockMvc.perform(get("/api/applications")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/jobs")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/stats")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/dashboard")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/user/alice@example.com")).andExpect(status().isUnauthorized());

        // Invalid token must fail with 401
        mockMvc.perform(get("/api/applications")
                        .header("Authorization", "Bearer not.a.valid.jwt"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.message").value("Invalid authentication token."));

        // Register two separate users
        String aliceToken = registerAndGetToken("alice@example.com", "AlicePass123!");
        String bobToken = registerAndGetToken("bob@example.com", "BobPass12345!");

        // Expired token must fail with 401
        LoginUser alice = loginRepository.findByEmailIgnoreCase("alice@example.com").orElseThrow();
        String expiredToken = jwtService.generateToken(alice, -5000L);
        mockMvc.perform(get("/api/applications")
                        .header("Authorization", "Bearer " + expiredToken))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.message").value("Authentication token has expired."));

        // Alice creates an application and linked Kanban card
        MvcResult createApp = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"Acme\",\"jobTitle\":\"Engineer\",\"status\":\"INTERVIEWING\",\"createKanbanCard\":true}"))
                .andExpect(status().isCreated())
                .andReturn();

        JsonNode createdNode = objectMapper.readTree(createApp.getResponse().getContentAsString());
        long aliceAppId = createdNode.get("id").asLong();
        long aliceCardId = createdNode.get("kanbanCardId").asLong();

        // Bob's stats and listings must be 0/empty
        mockMvc.perform(get("/api/stats").header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(0));
        mockMvc.perform(get("/api/applications").header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(0));

        // Bob cannot read, modify, or delete Alice's application or Kanban card by guessing ID
        mockMvc.perform(get("/api/applications/" + aliceAppId).header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());
        mockMvc.perform(patch("/api/applications/" + aliceAppId)
                        .header("Authorization", "Bearer " + bobToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"notes\":\"hijacked\"}"))
                .andExpect(status().isForbidden());
        mockMvc.perform(delete("/api/applications/" + aliceAppId).header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());
        mockMvc.perform(patch("/api/jobs/" + aliceCardId + "/status")
                        .header("Authorization", "Bearer " + bobToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"REJECTED\"}"))
                .andExpect(status().isForbidden());
        mockMvc.perform(delete("/api/jobs/" + aliceCardId).header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());

        // CORS restricts untrusted origin
        mockMvc.perform(options("/api/applications")
                        .header("Origin", "https://evil.example.com")
                        .header("Access-Control-Request-Method", "GET"))
                .andExpect(status().isForbidden());
    }

    @Test
    void passwordChangeRequiresCurrentPasswordAndAccountDeleteWorks() throws Exception {
        String token = registerAndGetToken("carol@example.com", "CarolPass123!");

        mockMvc.perform(put("/api/auth/password")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"currentPassword\":\"WrongPass!\",\"newPassword\":\"NewCarolPass123!\"}"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(put("/api/auth/password")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"currentPassword\":\"CarolPass123!\",\"newPassword\":\"NewCarolPass123!\"}"))
                .andExpect(status().isOk());

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"carol@example.com\",\"password\":\"NewCarolPass123!\"}"))
                .andExpect(status().isOk());

        mockMvc.perform(delete("/api/auth/account")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk());

        assertThat(loginRepository.findByEmailIgnoreCase("carol@example.com")).isEmpty();
    }

    private String registerAndGetToken(String email, String password) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"" + email + "\",\"password\":\"" + password + "\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("token").asText();
    }
}
