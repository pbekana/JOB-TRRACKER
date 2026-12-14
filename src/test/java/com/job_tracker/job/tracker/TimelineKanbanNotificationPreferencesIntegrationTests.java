package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lowagie.text.pdf.PdfReader;
import com.lowagie.text.pdf.parser.PdfTextExtractor;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.LinkedHashMap;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class TimelineKanbanNotificationPreferencesIntegrationTests extends TestMysqlBase {

    private static final byte[] SAMPLE_PNG = new byte[]{
            (byte) 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
            0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52
    };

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
    private NotificationRepository notificationRepository;

    @Autowired
    private ApplicationActivityRepository activityRepository;

    @Autowired
    private InterviewReminderScheduler interviewReminderScheduler;

    private String aliceToken;
    private String bobToken;

    @BeforeEach
    void setup() throws Exception {
        notificationRepository.deleteAll();
        activityRepository.deleteAll();
        compRepository.deleteAll();
        appRepository.deleteAll();
        imageRepository.deleteAll();
        loginRepository.deleteAll();

        aliceToken = registerUser("alice@example.com", "AlicePass123!");
        bobToken = registerUser("bob@example.com", "BobPass12345!");
    }

    private String registerUser(String email, String password) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"" + email + "\",\"password\":\"" + password + "\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("token").asText();
    }

    @Test
    void timelineTracksRealLifecycleEventsSupportsSearchAndExportsScopedPdf() throws Exception {
        String createAliceBody = objectMapper.writeValueAsString(new LinkedHashMap<>() {{
            put("company", "Acme Cloud");
            put("jobTitle", "Platform Engineer");
            put("interviewDate", "2026-06-20");
            put("interviewTime", "14:30");
            put("status", "INTERVIEWING");
            put("createKanbanCard", true);
        }});

        MvcResult createdRes = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createAliceBody))
                .andExpect(status().isCreated())
                .andReturn();

        JsonNode createdApp = objectMapper.readTree(createdRes.getResponse().getContentAsString());
        long aliceAppId = createdApp.get("id").asLong();
        long aliceCardId = createdApp.get("kanbanCardId").asLong();

        // Record Bob's private application (must never appear in Alice's timeline or PDF)
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + bobToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"SecretCorp\",\"jobTitle\":\"Principal Spy\"}"))
                .andExpect(status().isCreated());

        // Add interview completed milestone + move linked Kanban card to OFFER -> auto OFFER_RECEIVED
        mockMvc.perform(post("/api/applications/" + aliceAppId + "/events")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"eventType\":\"INTERVIEW_COMPLETED\",\"eventDate\":\"2026-06-25\",\"description\":\"Final panel completed\"}"))
                .andExpect(status().isCreated());

        mockMvc.perform(patch("/api/jobs/" + aliceCardId + "/status")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"OFFER\"}"))
                .andExpect(status().isOk());

        mockMvc.perform(post("/api/applications/" + aliceAppId + "/events")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"eventType\":\"OFFER_ACCEPTED\",\"eventDate\":\"2026-07-05\"}"))
                .andExpect(status().isCreated());

        // Fetch full timeline for Alice
        MvcResult timelineRes = mockMvc.perform(get("/api/timeline")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andReturn();

        JsonNode groups = objectMapper.readTree(timelineRes.getResponse().getContentAsString());
        assertThat(groups).hasSize(1);
        JsonNode events = groups.get(0).get("events");
        assertThat(events).hasSize(5);
        assertThat(events.get(0).get("eventType").asText()).isEqualTo("APPLICATION_SUBMITTED");
        assertThat(events.get(1).get("eventType").asText()).isEqualTo("INTERVIEW_SCHEDULED");
        assertThat(events.get(2).get("eventType").asText()).isEqualTo("INTERVIEW_COMPLETED");
        assertThat(events.get(3).get("eventType").asText()).isEqualTo("OFFER_RECEIVED");
        assertThat(events.get(4).get("eventType").asText()).isEqualTo("OFFER_ACCEPTED");

        // Search by company, title, and formatted date
        mockMvc.perform(get("/api/timeline?q=Acme")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1));

        mockMvc.perform(get("/api/timeline?q=June")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1));

        mockMvc.perform(get("/api/timeline?q=NonExistentCompany")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));

        // Cross-user isolation on timeline applicationId filter
        mockMvc.perform(get("/api/timeline?applicationId=" + aliceAppId)
                        .header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());

        // Export PDF and verify real data & absence of Bob's private data
        MvcResult pdfRes = mockMvc.perform(get("/api/timeline/export/pdf?lang=es")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(header().string(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_PDF_VALUE))
                .andReturn();

        byte[] pdfBytes = pdfRes.getResponse().getContentAsByteArray();
        assertThat(new String(pdfBytes, 0, 5, StandardCharsets.US_ASCII)).isEqualTo("%PDF-");

        try (PdfReader reader = new PdfReader(pdfBytes)) {
            PdfTextExtractor extractor = new PdfTextExtractor(reader);
            StringBuilder fullText = new StringBuilder();
            for (int p = 1; p <= reader.getNumberOfPages(); p++) {
                fullText.append(extractor.getTextFromPage(p)).append("\n");
            }
            String pdfText = fullText.toString();
            assertThat(pdfText).contains("Acme Cloud");
            assertThat(pdfText).contains("Platform Engineer");
            assertThat(pdfText).contains("Oferta aceptada");
            assertThat(pdfText).doesNotContain("SecretCorp");
        }
    }

    @Test
    void kanbanCardUpdatePersistsFieldsAndUploadedImagesIncludingReplaceAndRemove() throws Exception {
        MvcResult createdCardRes = mockMvc.perform(post("/api/jobs")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"title\":\"Frontend Dev - Nova\",\"date\":\"2026-05-01\",\"notes\":\"Initial note\",\"status\":\"APPLIED\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        long cardId = objectMapper.readTree(createdCardRes.getResponse().getContentAsString()).get("id").asLong();

        // Upload image 1 and image 2
        String imagePath1 = uploadSamplePng(aliceToken, "logo1.png");
        String imagePath2 = uploadSamplePng(aliceToken, "logo2.png");

        // Update card with image 1 and updated fields
        String putBody = objectMapper.writeValueAsString(new LinkedHashMap<>() {{
            put("title", "Senior Frontend Dev - Nova");
            put("date", "2026-05-12");
            put("notes", "Updated portfolio sent");
            put("imageUrl", imagePath1);
            put("status", "INTERVIEWING");
        }});

        mockMvc.perform(put("/api/jobs/" + cardId)
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(putBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.title").value("Senior Frontend Dev - Nova"))
                .andExpect(jsonPath("$.imageUrl").value(imagePath1))
                .andExpect(jsonPath("$.status").value("INTERVIEWING"));

        // Replace image using PATCH
        mockMvc.perform(patch("/api/jobs/" + cardId)
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"imageUrl\":\"" + imagePath2 + "\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.imageUrl").value(imagePath2));

        // Verify persisted image is downloadable with Alice's JWT
        mockMvc.perform(get(imagePath2)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(content().bytes(SAMPLE_PNG));

        // Remove image (reset to default)
        mockMvc.perform(patch("/api/jobs/" + cardId)
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"imageUrl\":\"\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.imageUrl").value("/images/default-company.png"));

        // Unsafe URL rejected & non-owner forbidden
        mockMvc.perform(patch("/api/jobs/" + cardId)
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"imageUrl\":\"javascript:alert(1)\"}"))
                .andExpect(status().isBadRequest());

        mockMvc.perform(put("/api/jobs/" + cardId)
                        .header("Authorization", "Bearer " + bobToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(putBody))
                .andExpect(status().isForbidden());
    }

    @Test
    void notificationsCreateDeduplicatedNewJobAndTimezoneAwareInterviewReminders() throws Exception {
        // Set Alice's timezone to America/New_York and language to es
        mockMvc.perform(put("/api/auth/preferences")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"preferredLanguage\":\"es\",\"timezone\":\"America/New_York\"}"))
                .andExpect(status().isOk());

        // Create active scheduled interview on 2026-08-10 at 14:00 America/New_York
        String appBody = objectMapper.writeValueAsString(new LinkedHashMap<>() {{
            put("company", "BrightTech");
            put("jobTitle", "Systems Architect");
            put("interviewDate", "2026-08-10");
            put("interviewTime", "14:00");
            put("status", "INTERVIEWING");
        }});
        MvcResult appRes = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(appBody))
                .andExpect(status().isCreated())
                .andReturn();
        long appId = objectMapper.readTree(appRes.getResponse().getContentAsString()).get("id").asLong();

        // Create a rejected application on same date -> must NOT trigger reminders
        String rejectedBody = objectMapper.writeValueAsString(new LinkedHashMap<>() {{
            put("company", "CancelledCo");
            put("jobTitle", "Old Role");
            put("interviewDate", "2026-08-10");
            put("interviewTime", "14:00");
            put("status", "REJECTED");
        }});
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(rejectedBody))
                .andExpect(status().isCreated());

        // Check NEW_JOB notifications recorded & Bob cannot read/modify Alice's notification
        MvcResult listRes = mockMvc.perform(get("/api/notifications")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode listJson = objectMapper.readTree(listRes.getResponse().getContentAsString());
        assertThat(listJson.get("unreadCount").asLong()).isEqualTo(2L);
        long firstNotifId = listJson.get("notifications").get(0).get("id").asLong();

        mockMvc.perform(patch("/api/notifications/" + firstNotifId + "/read")
                        .header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());

        // Run reminder scheduler at 24h before, 1h before, and at interview time in America/New_York
        Instant scheduledInstant = ZonedDateTime.of(2026, 8, 10, 14, 0, 0, 0, ZoneId.of("America/New_York")).toInstant();
        assertThat(interviewReminderScheduler.scanAndDispatchReminders(scheduledInstant.minusSeconds(23 * 3600))).isEqualTo(1);
        assertThat(interviewReminderScheduler.scanAndDispatchReminders(scheduledInstant.minusSeconds(23 * 3600))).isEqualTo(0); // dedup
        assertThat(interviewReminderScheduler.scanAndDispatchReminders(scheduledInstant.minusSeconds(35 * 60))).isEqualTo(1);
        assertThat(interviewReminderScheduler.scanAndDispatchReminders(scheduledInstant)).isEqualTo(1);

        // Verify all 3 reminder types exist for BrightTech, none for CancelledCo
        MvcResult afterReminders = mockMvc.perform(get("/api/notifications?unreadOnly=true")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode items = objectMapper.readTree(afterReminders.getResponse().getContentAsString()).get("notifications");
        assertThat(items).hasSize(5); // 2 NEW_JOB + 3 reminders for BrightTech only
        assertThat(items.toString()).contains("INTERVIEW_REMINDER_NOW");
        assertThat(items.toString()).contains("INTERVIEW_REMINDER_1H");
        assertThat(items.toString()).contains("INTERVIEW_REMINDER_24H");
        assertThat(items.toString()).doesNotContain("CancelledCo\",\"message\":\"Interview");

        // Cancelling the interview clears unread reminders
        mockMvc.perform(patch("/api/applications/" + appId)
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"REJECTED\"}"))
                .andExpect(status().isOk());

        mockMvc.perform(get("/api/notifications?unreadOnly=true")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.unreadCount").value(2));

        // Mark remaining read
        mockMvc.perform(post("/api/notifications/read-all")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.markedRead").value(2));
    }

    @Test
    void languageAndTimezonePersistAcrossLoginAndErrorsRespectAcceptLanguage() throws Exception {
        // Default language and timezone
        mockMvc.perform(get("/api/auth/me")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.preferredLanguage").value("en"))
                .andExpect(jsonPath("$.timezone").value("UTC"));

        // Persist Spanish + Madrid timezone
        mockMvc.perform(put("/api/auth/preferences")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"preferredLanguage\":\"es\",\"timezone\":\"Europe/Madrid\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.preferredLanguage").value("es"))
                .andExpect(jsonPath("$.timezone").value("Europe/Madrid"));

        // Invalid timezone rejected
        mockMvc.perform(put("/api/auth/preferences")
                        .header("Authorization", "Bearer " + aliceToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"preferredLanguage\":\"es\",\"timezone\":\"Invalid/Zone\"}"))
                .andExpect(status().isBadRequest());

        // Login again -> persisted preference returned
        MvcResult loginRes = mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"alice@example.com\",\"password\":\"AlicePass123!\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.user.preferredLanguage").value("es"))
                .andExpect(jsonPath("$.user.timezone").value("Europe/Madrid"))
                .andReturn();
        String freshToken = objectMapper.readTree(loginRes.getResponse().getContentAsString()).get("token").asText();

        // Dashboard weeklyActivity reflects newly created app today
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + freshToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"Madrid Labs\",\"jobTitle\":\"Java Dev\"}"))
                .andExpect(status().isCreated());

        MvcResult dashRes = mockMvc.perform(get("/api/dashboard")
                        .header("Authorization", "Bearer " + freshToken))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode dash = objectMapper.readTree(dashRes.getResponse().getContentAsString());
        assertThat(dash.get("totalApplications").asLong()).isEqualTo(1L);
        String todayKey = LocalDate.now(ZoneId.of("Europe/Madrid")).getDayOfWeek().name().substring(0, 3).toLowerCase();
        assertThat(dash.get("weeklyActivity").get(todayKey).asLong()).isEqualTo(1L);

        // Localized Spanish validation error
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + freshToken)
                        .header("Accept-Language", "es")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"\",\"jobTitle\":\"\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Validación fallida."))
                .andExpect(jsonPath("$.fieldErrors.company").value("La empresa es obligatoria"))
                .andExpect(jsonPath("$.fieldErrors.jobTitle").value("El puesto es obligatorio"));
    }

    private String uploadSamplePng(String jwtToken, String fileName) throws Exception {
        MockMultipartFile file = new MockMultipartFile(
                "file", fileName, "image/png", SAMPLE_PNG
        );
        MvcResult res = mockMvc.perform(multipart("/api/images/upload")
                        .file(file)
                        .header("Authorization", "Bearer " + jwtToken))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("path").asText();
    }
}
