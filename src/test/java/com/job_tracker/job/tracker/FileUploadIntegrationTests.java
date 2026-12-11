package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class FileUploadIntegrationTests extends TestMysqlBase {

    private static final byte[] SAMPLE_PDF = "%PDF-1.4\n1 0 obj\n<<>>\nendobj\n".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] SAMPLE_PNG = new byte[]{
            (byte) 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D
    };

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private LoginRepository loginRepository;

    @Autowired
    private ImageRepository imageRepository;

    private String aliceToken;
    private String bobToken;

    @BeforeEach
    void setup() throws Exception {
        imageRepository.deleteAll();
        loginRepository.deleteAll();

        aliceToken = register("file.alice@example.com", "AliceFiles123!");
        bobToken = register("file.bob@example.com", "BobFiles12345!");
    }

    @Test
    void uploadDocumentsAndImagesWithOwnerAccessControl() throws Exception {
        MockMultipartFile resume = new MockMultipartFile(
                "resume", "../../evil_resume.pdf", "application/pdf", SAMPLE_PDF
        );
        MockMultipartFile cover = new MockMultipartFile(
                "coverLetter", "cover.txt", "text/plain", "Hello hiring team".getBytes(StandardCharsets.UTF_8)
        );

        MvcResult uploadRes = mockMvc.perform(multipart("/api/uploads")
                        .file(resume)
                        .file(cover)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.resumePath").isNotEmpty())
                .andExpect(jsonPath("$.coverLetterPath").isNotEmpty())
                .andReturn();

        JsonNode uploadJson = objectMapper.readTree(uploadRes.getResponse().getContentAsString());
        String resumePath = uploadJson.get("resumePath").asText();
        assertThat(resumePath).startsWith("/uploads/").endsWith(".pdf");
        assertThat(resumePath).doesNotContain("evil_resume");

        // Unauthenticated download blocked
        mockMvc.perform(get(resumePath)).andExpect(status().isUnauthorized());

        // Cross-user download blocked
        mockMvc.perform(get(resumePath).header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());

        // Owner download succeeds with nosniff header
        mockMvc.perform(get(resumePath).header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(header().string("X-Content-Type-Options", "nosniff"))
                .andExpect(content().bytes(SAMPLE_PDF));

        // Image upload & delete
        MockMultipartFile image = new MockMultipartFile(
                "file", "logo.png", "image/png", SAMPLE_PNG
        );
        MvcResult imgRes = mockMvc.perform(multipart("/api/images/upload")
                        .file(image)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.category").value("IMAGE"))
                .andReturn();

        long imgId = objectMapper.readTree(imgRes.getResponse().getContentAsString()).get("id").asLong();

        mockMvc.perform(delete("/api/images/" + imgId).header("Authorization", "Bearer " + bobToken))
                .andExpect(status().isForbidden());

        mockMvc.perform(delete("/api/images/" + imgId).header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isNoContent());
    }

    @Test
    void rejectsDangerousExtensionsSpoofedMagicBytesAndOversizedUploadsWith413() throws Exception {
        // Disallowed extension
        MockMultipartFile exe = new MockMultipartFile(
                "resume", "malware.exe", "application/octet-stream", "MZ".getBytes(StandardCharsets.US_ASCII)
        );
        mockMvc.perform(multipart("/api/uploads")
                        .file(exe)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isBadRequest());

        // Spoofed PDF extension with HTML payload
        MockMultipartFile spoofedPdf = new MockMultipartFile(
                "resume", "fake.pdf", "application/pdf", "<script>alert(1)</script>".getBytes(StandardCharsets.UTF_8)
        );
        mockMvc.perform(multipart("/api/uploads")
                        .file(spoofedPdf)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isBadRequest());

        // Oversized image (> 512 KB configured for test) returns HTTP 413
        byte[] oversizedPng = new byte[600 * 1024];
        System.arraycopy(SAMPLE_PNG, 0, oversizedPng, 0, SAMPLE_PNG.length);
        MockMultipartFile bigImg = new MockMultipartFile("file", "big.png", "image/png", oversizedPng);

        mockMvc.perform(multipart("/api/images/upload")
                        .file(bigImg)
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isPayloadTooLarge());

        // Path traversal attempt on download rejected
        mockMvc.perform(get("/api/uploads/..%2F..%2Fetc%2Fpasswd")
                        .header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isBadRequest());
    }

    @Test
    void uploadConfigEndpointExposesConfiguredLimits() throws Exception {
        mockMvc.perform(get("/api/uploads/config").header("Authorization", "Bearer " + aliceToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.maxDocumentBytes").value(1048576))
                .andExpect(jsonPath("$.maxImageBytes").value(524288));
    }

    private String register(String email, String password) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"" + email + "\",\"password\":\"" + password + "\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("token").asText();
    }
}
