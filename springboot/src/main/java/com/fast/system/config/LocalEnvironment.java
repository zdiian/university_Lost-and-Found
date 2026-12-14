package com.fast.system.config;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.env.EnvironmentPostProcessor;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** 只加载当前项目的后端配置。系统环境和 JVM 属性优先，客户端不读取此文件。 */
public final class LocalEnvironment implements EnvironmentPostProcessor {
    private static final List<String> OPTIONAL = List.of("MAIL_ENABLED", "MAIL_HOST", "MAIL_PORT",
            "MAIL_SECURITY", "MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_FROM",
            "WX_SECURITY_CHECK_ENABLED", "WX_SECURITY_API_BASE", "WX_SECURITY_FAIL_OPEN", "WX_SECURITY_TIMEOUT_MS",
            "RATE_LIMIT_ENABLED", "RATE_LIMIT_AUTH_PER_MIN", "RATE_LIMIT_AI_PER_MIN",
            "RATE_LIMIT_UPLOAD_PER_MIN", "RATE_LIMIT_VIEWS_PER_MIN");
    private static final List<String> REQUIRED = List.of(
            "DB_HOST", "DB_PORT", "DB_NAME", "DB_USERNAME", "DB_PASSWORD", "DB_PARAMS",
            "JWT_SECRET", "DEEPSEEK_API_KEY", "WX_APPID", "WX_SECRET", "FILE_UPLOAD_PATH", "SERVER_PORT");

    @Override
    public void postProcessEnvironment(ConfigurableEnvironment env, SpringApplication application) {
        Path root = Path.of("").toAbsolutePath();
        if (Files.isRegularFile(root.resolve("pom.xml")) && root.endsWith("springboot")) {
            root = root.getParent();
        }
        Path file = root.resolve(".env");
        if (Files.exists(file)) {
            Map<String, Object> values = new HashMap<>();
            try {
                for (String line : Files.readAllLines(file, StandardCharsets.UTF_8)) {
                    String entry = line.replace("\uFEFF", "").stripLeading();
                    if (entry.isBlank() || entry.startsWith("#")) continue;
                    int sep = entry.indexOf('=');
                    if (sep < 1) throw new IllegalStateException(".env 格式错误，请使用 KEY=value");
                    String key = entry.substring(0, sep).trim();
                    if (REQUIRED.contains(key) || OPTIONAL.contains(key)) {
                        values.put(key, entry.substring(sep + 1));
                    }
                }
            } catch (IOException e) {
                throw new IllegalStateException("无法读取项目根目录 .env，请检查编码与权限");
            }
            env.getPropertySources().addLast(new MapPropertySource("projectLocalEnv", values));
        }
        List<String> missing = new ArrayList<>();
        for (String key : REQUIRED) {
            if (env.getProperty(key, "").isBlank()) missing.add(key);
        }
        if (!missing.isEmpty()) {
            throw new IllegalStateException("缺少后端配置，请检查系统环境或根目录 .env 中的 " + String.join(", ", missing));
        }
        if (env.getRequiredProperty("JWT_SECRET").getBytes(StandardCharsets.UTF_8).length < 32) {
            throw new IllegalStateException("JWT_SECRET 长度不足 32 字节");
        }
    }
}
