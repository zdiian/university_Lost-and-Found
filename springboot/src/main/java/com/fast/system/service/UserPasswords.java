package com.fast.system.service;

import com.fast.system.exception.BusinessException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

@Component
public final class UserPasswords {
    private static final Pattern BCRYPT = Pattern.compile("^\\$2[aby]?\\$\\d{2}\\$[./A-Za-z0-9]{53}$");
    private final PasswordEncoder encoder;

    public UserPasswords(PasswordEncoder encoder) {
        this.encoder = encoder;
    }

    public static boolean isBcrypt(String value) {
        return value != null && BCRYPT.matcher(value).matches();
    }

    public String encode(String raw) {
        if (raw == null || raw.isBlank() || raw.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new BusinessException("密码不能为空，且 UTF-8 编码不能超过 72 字节");
        }
        if (raw.startsWith("$2") || raw.startsWith("{bcrypt}")) {
            throw new BusinessException("请提交新密码，不能使用哈希值");
        }
        return encoder.encode(raw);
    }

    public boolean matches(String raw, String stored) {
        return raw != null && !raw.isBlank() && raw.getBytes(StandardCharsets.UTF_8).length <= 72
                && isBcrypt(stored) && encoder.matches(raw, stored);
    }
}
