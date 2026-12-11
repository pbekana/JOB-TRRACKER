package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.Image;
import com.job_tracker.job.tracker.ImageRepository;
import com.job_tracker.job.tracker.LoginUser;
import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.PayloadTooLargeException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.core.io.UrlResource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.net.MalformedURLException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

@Service
public class FileStorageService {

    public static final Set<String> ALLOWED_DOCUMENT_EXTENSIONS = Set.of("pdf", "doc", "docx", "txt", "rtf");
    public static final Set<String> ALLOWED_IMAGE_EXTENSIONS = Set.of("png", "jpg", "jpeg", "gif", "webp");

    private final ImageRepository imageRepository;
    private final CurrentUserService currentUserService;
    private final Path uploadRoot;
    private final long maxDocumentBytes;
    private final long maxImageBytes;

    public FileStorageService(
            ImageRepository imageRepository,
            CurrentUserService currentUserService,
            @Value("${upload.dir:uploads}") String uploadDir,
            @Value("${app.upload.max-document-bytes:10485760}") long maxDocumentBytes,
            @Value("${app.upload.max-image-bytes:5242880}") long maxImageBytes
    ) {
        this.imageRepository = imageRepository;
        this.currentUserService = currentUserService;
        this.uploadRoot = Paths.get(uploadDir).toAbsolutePath().normalize();
        this.maxDocumentBytes = maxDocumentBytes;
        this.maxImageBytes = maxImageBytes;
    }

    @PostConstruct
    public void init() {
        try {
            Files.createDirectories(uploadRoot);
        } catch (IOException ex) {
            throw new IllegalStateException("Cannot create upload directory: " + uploadRoot, ex);
        }
    }

    public long getMaxDocumentBytes() {
        return maxDocumentBytes;
    }

    public long getMaxImageBytes() {
        return maxImageBytes;
    }

    @Transactional
    public Image storeDocument(MultipartFile file) {
        return storeInternal(file, "DOCUMENT", ALLOWED_DOCUMENT_EXTENSIONS, maxDocumentBytes);
    }

    @Transactional
    public Image storeImage(MultipartFile file) {
        return storeInternal(file, "IMAGE", ALLOWED_IMAGE_EXTENSIONS, maxImageBytes);
    }

    @Transactional(readOnly = true)
    public StoredFileHandle loadOwnedFile(String fileName) {
        LoginUser owner = currentUserService.requireCurrentUser();
        if (fileName == null || fileName.isBlank()
                || fileName.contains("..") || fileName.contains("/") || fileName.contains("\\")) {
            throw new BadRequestException("Invalid file name.");
        }

        Image record = imageRepository.findByName(fileName)
                .orElseThrow(() -> new ResourceNotFoundException("File not found: " + fileName));

        if (record.getOwner() == null || !record.getOwner().getId().equals(owner.getId())) {
            throw new ForbiddenAccessException("You do not have permission to access this file.");
        }

        Path resolved = resolveSafePath(record.getName());
        if (!Files.exists(resolved) || !Files.isRegularFile(resolved)) {
            throw new ResourceNotFoundException("File missing on storage: " + fileName);
        }

        try {
            Resource resource = new UrlResource(resolved.toUri());
            return new StoredFileHandle(record, resource);
        } catch (MalformedURLException ex) {
            throw new ResourceNotFoundException("Invalid file resource: " + fileName);
        }
    }

    @Transactional
    public void deleteOwnedFile(Long id) {
        LoginUser owner = currentUserService.requireCurrentUser();
        Image record = imageRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException("File not found with id: " + id));
        if (record.getOwner() == null || !record.getOwner().getId().equals(owner.getId())) {
            throw new ForbiddenAccessException("You do not have permission to delete this file.");
        }
        deleteDiskFileQuietly(record.getName());
        imageRepository.delete(record);
    }

    @Transactional
    public void deleteAllFilesForOwner(Long ownerId) {
        for (Image img : imageRepository.findAll()) {
            if (img.getOwner() != null && img.getOwner().getId().equals(ownerId)) {
                deleteDiskFileQuietly(img.getName());
            }
        }
    }

    private Image storeInternal(
            MultipartFile file,
            String category,
            Set<String> allowedExtensions,
            long maxBytes
    ) {
        LoginUser owner = currentUserService.requireCurrentUser();

        if (file == null || file.isEmpty()) {
            throw new BadRequestException("Uploaded file must not be empty.");
        }
        if (file.getSize() > maxBytes) {
            throw new PayloadTooLargeException(
                    "File size (" + file.getSize() + " bytes) exceeds maximum limit of " + maxBytes + " bytes for " + category + "."
            );
        }

        String originalName = Paths.get(Objects.requireNonNullElse(file.getOriginalFilename(), "file")).getFileName().toString();
        String ext = extractExtension(originalName);
        if (ext.isEmpty() || !allowedExtensions.contains(ext)) {
            throw new BadRequestException(
                    "Unsupported " + category.toLowerCase() + " file extension '." + ext + "'. Allowed: " + allowedExtensions
            );
        }

        byte[] content;
        try {
            content = file.getBytes();
        } catch (IOException ex) {
            throw new BadRequestException("Failed to read uploaded file.");
        }
        if (content.length == 0) {
            throw new BadRequestException("Uploaded file must not be empty.");
        }
        if (content.length > maxBytes) {
            throw new PayloadTooLargeException("Uploaded file exceeds maximum allowed size.");
        }

        String detectedContentType = validateContentMagicBytes(ext, content, file.getContentType());
        String serverFileName = UUID.randomUUID() + "." + ext;
        Path destination = resolveSafePath(serverFileName);

        try {
            Files.createDirectories(uploadRoot);
            Files.write(destination, content, StandardOpenOption.CREATE_NEW);
        } catch (IOException ex) {
            throw new IllegalStateException("Failed to save uploaded file.", ex);
        }

        Image record = new Image();
        record.setOwner(owner);
        record.setName(serverFileName);
        record.setOriginalName(originalName.length() > 255 ? originalName.substring(0, 255) : originalName);
        record.setType(detectedContentType);
        record.setCategory(category);
        record.setSizeBytes((long) content.length);
        record.setPath("/uploads/" + serverFileName);

        return imageRepository.save(record);
    }

    private Path resolveSafePath(String fileName) {
        Path resolved = uploadRoot.resolve(fileName).normalize();
        if (!resolved.startsWith(uploadRoot)) {
            throw new BadRequestException("Invalid storage path.");
        }
        return resolved;
    }

    private void deleteDiskFileQuietly(String fileName) {
        if (fileName == null || fileName.isBlank()) {
            return;
        }
        try {
            Path resolved = resolveSafePath(fileName);
            Files.deleteIfExists(resolved);
        } catch (IOException | BadRequestException ignored) {
        }
    }

    private String extractExtension(String filename) {
        int idx = filename.lastIndexOf('.');
        if (idx < 0 || idx == filename.length() - 1) {
            return "";
        }
        return filename.substring(idx + 1).toLowerCase(Locale.ROOT).trim();
    }

    private String validateContentMagicBytes(String ext, byte[] bytes, String declaredMime) {
        String mime = declaredMime != null ? declaredMime.toLowerCase(Locale.ROOT) : "";
        return switch (ext) {
            case "pdf" -> {
                if (!startsWithAscii(bytes, "%PDF-")) {
                    throw new BadRequestException("File content does not match PDF signature.");
                }
                yield "application/pdf";
            }
            case "docx" -> {
                if (bytes.length < 4 || bytes[0] != 0x50 || bytes[1] != 0x4B || bytes[2] != 0x03 || bytes[3] != 0x04) {
                    throw new BadRequestException("File content does not match DOCX signature.");
                }
                yield "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
            }
            case "doc" -> {
                if (bytes.length < 4
                        || (bytes[0] & 0xFF) != 0xD0
                        || (bytes[1] & 0xFF) != 0xCF
                        || (bytes[2] & 0xFF) != 0x11
                        || (bytes[3] & 0xFF) != 0xE0) {
                    throw new BadRequestException("File content does not match DOC signature.");
                }
                yield "application/msword";
            }
            case "rtf" -> {
                if (!startsWithAscii(bytes, "{\\rtf")) {
                    throw new BadRequestException("File content does not match RTF signature.");
                }
                yield "application/rtf";
            }
            case "txt" -> {
                if (!isPlainUtf8Text(bytes)) {
                    throw new BadRequestException("File content is not valid plain UTF-8 text.");
                }
                yield "text/plain";
            }
            case "png" -> {
                if (bytes.length < 8
                        || (bytes[0] & 0xFF) != 0x89 || bytes[1] != 0x50 || bytes[2] != 0x4E || bytes[3] != 0x47
                        || bytes[4] != 0x0D || bytes[5] != 0x0A || bytes[6] != 0x1A || bytes[7] != 0x0A) {
                    throw new BadRequestException("File content does not match PNG signature.");
                }
                yield "image/png";
            }
            case "jpg", "jpeg" -> {
                if (bytes.length < 3
                        || (bytes[0] & 0xFF) != 0xFF || (bytes[1] & 0xFF) != 0xD8 || (bytes[2] & 0xFF) != 0xFF) {
                    throw new BadRequestException("File content does not match JPEG signature.");
                }
                yield "image/jpeg";
            }
            case "gif" -> {
                if (!startsWithAscii(bytes, "GIF87a") && !startsWithAscii(bytes, "GIF89a")) {
                    throw new BadRequestException("File content does not match GIF signature.");
                }
                yield "image/gif";
            }
            case "webp" -> {
                if (bytes.length < 12
                        || !startsWithAscii(bytes, "RIFF")
                        || bytes[8] != 'W' || bytes[9] != 'E' || bytes[10] != 'B' || bytes[11] != 'P') {
                    throw new BadRequestException("File content does not match WEBP signature.");
                }
                yield mime.startsWith("image/") ? mime : "image/webp";
            }
            default -> throw new BadRequestException("Unsupported file extension.");
        };
    }

    private boolean startsWithAscii(byte[] bytes, String prefix) {
        byte[] expected = prefix.getBytes(StandardCharsets.US_ASCII);
        if (bytes.length < expected.length) {
            return false;
        }
        for (int i = 0; i < expected.length; i++) {
            if (bytes[i] != expected[i]) {
                return false;
            }
        }
        return true;
    }

    private boolean isPlainUtf8Text(byte[] bytes) {
        for (byte b : bytes) {
            if (b == 0) {
                return false;
            }
        }
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes));
            return true;
        } catch (CharacterCodingException ex) {
            return false;
        }
    }

    public record StoredFileHandle(Image metadata, Resource resource) {}
}
