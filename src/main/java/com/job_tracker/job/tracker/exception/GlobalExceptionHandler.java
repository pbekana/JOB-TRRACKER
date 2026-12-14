package com.job_tracker.job.tracker.exception;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

@RestControllerAdvice
public class GlobalExceptionHandler {

    private final MessageSource messageSource;

    public GlobalExceptionHandler() {
        this.messageSource = null;
    }

    @Autowired
    public GlobalExceptionHandler(MessageSource messageSource) {
        this.messageSource = messageSource;
    }

    @ExceptionHandler(ResourceNotFoundException.class)
    public ResponseEntity<Map<String, Object>> handleNotFound(ResourceNotFoundException ex, HttpServletRequest req) {
        return build(HttpStatus.NOT_FOUND, translateNotFoundOrRaw(ex.getMessage(), req), req.getRequestURI(), null);
    }

    @ExceptionHandler({ForbiddenAccessException.class, AccessDeniedException.class})
    public ResponseEntity<Map<String, Object>> handleForbidden(Exception ex, HttpServletRequest req) {
        return build(HttpStatus.FORBIDDEN, translateKnown(ex.getMessage(), req), req.getRequestURI(), null);
    }

    @ExceptionHandler(AuthenticationException.class)
    public ResponseEntity<Map<String, Object>> handleUnauthorized(AuthenticationException ex, HttpServletRequest req) {
        return build(HttpStatus.UNAUTHORIZED, translateKnown(ex.getMessage(), req), req.getRequestURI(), null);
    }

    @ExceptionHandler(ConflictException.class)
    public ResponseEntity<Map<String, Object>> handleConflict(ConflictException ex, HttpServletRequest req) {
        return build(HttpStatus.CONFLICT, translateKnown(ex.getMessage(), req), req.getRequestURI(), null);
    }

    @ExceptionHandler({PayloadTooLargeException.class, MaxUploadSizeExceededException.class})
    public ResponseEntity<Map<String, Object>> handlePayloadTooLarge(Exception ex, HttpServletRequest req) {
        String msg = ex instanceof MaxUploadSizeExceededException
                ? lookup("error.upload.too_large", "Uploaded file exceeds maximum allowed server size.", req)
                : translateKnown(ex.getMessage(), req);
        return build(HttpStatus.PAYLOAD_TOO_LARGE, msg, req.getRequestURI(), null);
    }

    @ExceptionHandler({BadRequestException.class, HttpMessageNotReadableException.class, IllegalArgumentException.class})
    public ResponseEntity<Map<String, Object>> handleBadRequest(Exception ex, HttpServletRequest req) {
        String msg = ex instanceof HttpMessageNotReadableException
                ? lookup("error.json.malformed", "Malformed or invalid JSON request payload.", req)
                : translateKnown(ex.getMessage(), req);
        return build(HttpStatus.BAD_REQUEST, msg, req.getRequestURI(), null);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, Object>> handleValidation(MethodArgumentNotValidException ex, HttpServletRequest req) {
        Map<String, String> fields = new LinkedHashMap<>();
        for (FieldError err : ex.getBindingResult().getFieldErrors()) {
            fields.put(err.getField(), translateKnown(err.getDefaultMessage(), req));
        }
        String summary = lookup("error.validation.failed", "Validation failed.", req);
        return build(HttpStatus.BAD_REQUEST, summary, req.getRequestURI(), fields);
    }

    private String translateKnown(String rawMessage, HttpServletRequest req) {
        if (rawMessage == null || rawMessage.isBlank() || messageSource == null || !isSpanishRequest(req)) {
            return rawMessage;
        }
        String normalizedKey = rawMessage.trim()
                .toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]+", "_")
                .replaceAll("^_+|_+$", "");
        return messageSource.getMessage("msg." + normalizedKey, null, rawMessage, Locale.forLanguageTag("es"));
    }

    private String translateNotFoundOrRaw(String rawMessage, HttpServletRequest req) {
        if (rawMessage == null || !isSpanishRequest(req)) {
            return rawMessage;
        }
        if (rawMessage.startsWith("Application not found with id: ")) {
            return "Postulación no encontrada con id: " + rawMessage.substring("Application not found with id: ".length());
        }
        if (rawMessage.startsWith("Kanban card not found with id: ")) {
            return "Tarjeta Kanban no encontrada con id: " + rawMessage.substring("Kanban card not found with id: ".length());
        }
        if (rawMessage.startsWith("Notification not found with id: ")) {
            return "Notificación no encontrada con id: " + rawMessage.substring("Notification not found with id: ".length());
        }
        return translateKnown(rawMessage, req);
    }

    private String lookup(String code, String defaultMsg, HttpServletRequest req) {
        if (messageSource == null || !isSpanishRequest(req)) {
            return defaultMsg;
        }
        return messageSource.getMessage(code, null, defaultMsg, Locale.forLanguageTag("es"));
    }

    private boolean isSpanishRequest(HttpServletRequest req) {
        if (req == null) return false;
        String acceptLang = req.getHeader("Accept-Language");
        if (acceptLang != null && acceptLang.trim().toLowerCase(Locale.ROOT).startsWith("es")) {
            return true;
        }
        Locale locale = req.getLocale();
        return locale != null && "es".equalsIgnoreCase(locale.getLanguage());
    }

    private ResponseEntity<Map<String, Object>> build(
            HttpStatus status,
            String message,
            String path,
            Map<String, String> fieldErrors
    ) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("timestamp", Instant.now().toString());
        body.put("status", status.value());
        body.put("error", status.getReasonPhrase());
        body.put("message", message);
        body.put("path", path);
        if (fieldErrors != null && !fieldErrors.isEmpty()) {
            body.put("fieldErrors", fieldErrors);
        }
        return ResponseEntity.status(status).body(body);
    }
}
