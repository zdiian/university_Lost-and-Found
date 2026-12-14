package com.fast.system.service;

import com.fast.system.exception.BusinessException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublisher;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

@Slf4j
@Service
public class WxContentSecurityService {
    private static final String JSON = "application/json";
    private final ObjectMapper mapper;
    private final HttpClient client;
    private final Duration timeout;
    private final String apiBase;
    private final String appId;
    private final String secret;
    private final boolean enabled;
    private final boolean failOpen;
    private String cachedToken;
    private Instant refreshAt;

    public WxContentSecurityService(ObjectMapper mapper, @Value("${wx.appid}") String appId,
            @Value("${wx.secret}") String secret, @Value("${wx.security.enabled}") boolean enabled,
            @Value("${wx.security.api-base}") String apiBase, @Value("${wx.security.fail-open}") boolean failOpen,
            @Value("${wx.security.timeout-ms}") int timeoutMs) {
        this.mapper = mapper;
        this.appId = appId;
        this.secret = secret;
        this.enabled = enabled;
        this.apiBase = apiBase.replaceFirst("/+$", "");
        this.failOpen = failOpen;
        this.timeout = Duration.ofMillis(timeoutMs);
        this.client = HttpClient.newBuilder().connectTimeout(timeout).build();
    }

    public void checkText(String openId, int scene, String... segments) {
        if (!enabled || !StringUtils.hasText(openId) || segments == null) return;
        String content = Arrays.stream(segments).filter(StringUtils::hasText)
                .collect(Collectors.joining("\n")).strip();
        if (content.isEmpty()) return;
        JsonNode result;
        try {
            byte[] body = mapper.writeValueAsBytes(Map.of("content", content, "version", 2,
                    "scene", scene, "openid", openId));
            result = check("/wxa/msg_sec_check", JSON, BodyPublishers.ofByteArray(body));
        } catch (Exception failure) {
            handleFailure(failure);
            return;
        }
        String suggest = result.path("result").path("suggest").asText();
        int code = result.path("errcode").asInt(-1);
        if (code == 87014 || "risky".equals(suggest) || "review".equals(suggest)) {
            throw new BusinessException("内容包含违规敏感信息，请修改后重试");
        }
        if (code != 0 || !"pass".equals(suggest)) unavailable();
    }

    // 关闭检测和无微信身份时不把上传文件读入内存。
    public void checkImage(String openId, MultipartFile file) throws IOException {
        if (enabled && StringUtils.hasText(openId)) checkImage(openId, file.getBytes(), file.getContentType());
    }

    public void checkImage(String openId, byte[] imageBytes, String contentType) {
        if (!enabled || !StringUtils.hasText(openId) || imageBytes == null || imageBytes.length == 0) return;
        int code;
        try {
            if (imageBytes.length > WxImagePreview.MAX_BYTES) {
                imageBytes = WxImagePreview.jpeg(imageBytes);
                contentType = "image/jpeg";
            }
            String boundary = UUID.randomUUID().toString();
            JsonNode result = check("/wxa/img_sec_check", "multipart/form-data; boundary=" + boundary,
                    multipart(boundary, imageBytes, contentType));
            code = result.path("errcode").asInt(-1);
        } catch (Exception failure) {
            handleFailure(failure);
            return;
        }
        if (code == 87014) throw new BusinessException("图片包含违规敏感信息，请更换后重试");
        if (code != 0) unavailable();
    }

    private BodyPublisher multipart(String boundary, byte[] bytes, String contentType) {
        String type = contentType != null && contentType.matches("image/[a-zA-Z0-9.+-]+")
                ? contentType : "application/octet-stream";
        String filename = switch (type) {
            case "image/jpeg" -> "image.jpg";
            case "image/png" -> "image.png";
            default -> "image";
        };
        String header = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"media\"; filename=\""
                + filename + "\"\r\nContent-Type: " + type + "\r\n\r\n";
        return BodyPublishers.concat(BodyPublishers.ofString(header), BodyPublishers.ofByteArray(bytes),
                BodyPublishers.ofString("\r\n--" + boundary + "--\r\n"));
    }

    private JsonNode check(String path, String contentType, BodyPublisher body) throws Exception {
        for (int attempt = 0; attempt < 2; attempt++) {
            String token = accessToken();
            if (token == null) continue;
            JsonNode result = post(path + "?access_token=" + URLEncoder.encode(token, StandardCharsets.UTF_8),
                    contentType, body);
            int code = result.path("errcode").asInt(-1);
            if (code != 40001 && code != 42001) return result;
            synchronized (this) {
                // 并发请求可能已刷新，不清除后来获取的凭据。
                if (token.equals(cachedToken)) cachedToken = null;
            }
        }
        throw new IOException();
    }

    private synchronized String accessToken() throws Exception {
        Instant now = Instant.now();
        if (cachedToken != null && now.isBefore(refreshAt)) return cachedToken;
        byte[] body = mapper.writeValueAsBytes(Map.of("grant_type", "client_credential",
                "appid", appId, "secret", secret));
        cachedToken = null;
        JsonNode result = post("/cgi-bin/stable_token", JSON, BodyPublishers.ofByteArray(body));
        int code = result.path("errcode").asInt(0);
        if (code == 40001 || code == 42001) return null;
        String token = result.path("access_token").asText("");
        long expires = result.path("expires_in").asLong();
        if (code != 0 || token.isBlank() || expires <= 0) throw new IOException();
        refreshAt = now.plusSeconds(expires - 300);
        cachedToken = token;
        return token;
    }

    private JsonNode post(String path, String type, BodyPublisher body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(apiBase + path)).timeout(timeout)
                .header("Content-Type", type).POST(body).build();
        var pending = client.sendAsync(request, HttpResponse.BodyHandlers.ofByteArray());
        try {
            var response = pending.get(timeout.toMillis(), TimeUnit.MILLISECONDS);
            if (response.statusCode() != 200) throw new IOException();
            return mapper.readTree(response.body());
        } finally {
            pending.cancel(true);
        }
    }

    private void handleFailure(Exception failure) {
        if (failure instanceof InterruptedException) Thread.currentThread().interrupt();
        unavailable();
    }

    private void unavailable() {
        // 异常可能带有完整 URL、请求或响应，不复制到日志。
        log.warn("微信内容安全校验服务异常，处理方式为{}", failOpen ? "放行" : "阻断");
        if (!failOpen) throw new BusinessException("内容安全校验服务暂不可用，请稍后重试");
    }
}
