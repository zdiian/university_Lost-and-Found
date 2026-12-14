package com.fast.system.utils;

import com.fast.system.config.fastConfig;
import com.fast.system.exception.BusinessException;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

public final class Uploads {
    private static final Set<String> IMAGES = Set.of("jpg", "jpeg", "png", "gif", "webp", "bmp");
    private static final Set<String> DOCUMENTS = Set.of("pdf", "doc", "docx", "xls", "xlsx", "ppt",
            "pptx", "txt", "zip", "rar");

    private Uploads() {}

    private static String extension(MultipartFile file) {
        String original = file.getOriginalFilename();
        return original == null ? "" : original.substring(original.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
    }

    public static boolean isImage(MultipartFile file) {
        return IMAGES.contains(extension(file)) || (file.getContentType() != null
                && file.getContentType().toLowerCase(Locale.ROOT).startsWith("image/"));
    }

    public static String save(MultipartFile file, boolean avatar) throws IOException {
        if (file.isEmpty()) throw new BusinessException("请选择非空文件");
        String ext = extension(file);
        // 小程序临时头像有时没有原文件后缀。
        if (avatar && !IMAGES.contains(ext)) {
            ext = switch (String.valueOf(file.getContentType())) {
                case "image/png" -> "png";
                case "image/jpeg" -> "jpg";
                default -> "";
            };
        }
        if (!IMAGES.contains(ext) && (avatar || !DOCUMENTS.contains(ext))) {
            throw new BusinessException("不支持此文件格式");
        }
        Path directory = Path.of(fastConfig.getProfile(), avatar ? "avatar" : "upload");
        Files.createDirectories(directory);
        String filename = UUID.randomUUID().toString().replace("-", "") + "." + ext;
        try (InputStream stream = file.getInputStream()) {
            Files.copy(stream, directory.resolve(filename));
        }
        return filename;
    }
}
