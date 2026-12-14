package com.fast.mail.service;

import com.fast.system.exception.BusinessException;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

/** 单实例短期验证码。仅在内存中保存加盐摘要，发送网络请求期间不持有锁。 */
@Component
public class EmailCodes {
    static final int TTL_SECONDS = 600;
    static final int RESEND_SECONDS = 60;
    private static final Pattern ADDRESS = Pattern.compile(
            "[a-zA-Z0-9_%+~-]+(?:[.][a-zA-Z0-9_%+~-]+)*@"
            + "(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?[.])+[a-zA-Z]{2,63}");
    private final SecureRandom random = new SecureRandom();
    private final byte[] salt = random.generateSeed(32);
    private final Map<Long, Challenge> pending = new HashMap<>();
    private final Map<String, ArrayDeque<Long>> requests = new HashMap<>();
    private final Clock clock;

    private record Challenge(byte[] digest, long expires, int remaining) {}

    public EmailCodes() {
        this(Clock.systemUTC());
    }

    EmailCodes(Clock clock) {
        this.clock = clock;
    }

    static String normalize(String input) {
        String address = input == null ? "" : input.strip();
        if (address.length() > 254 || address.indexOf('@') > 64 || !ADDRESS.matcher(address).matches()) {
            throw new BusinessException("请填写有效的邮箱地址");
        }
        int at = address.indexOf('@');
        return address.substring(0, at) + address.substring(at).toLowerCase(Locale.ROOT);
    }

    private byte[] hash(String input) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(salt);
            return digest.digest(input.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    synchronized String issue(Long id, String email) {
        long now = clock.instant().getEpochSecond();
        pending.values().removeIf(c -> c.expires <= now);
        requests.values().removeIf(times -> {
            while (!times.isEmpty() && times.peekFirst() <= now - 3600) times.removeFirst();
            return times.isEmpty();
        });
        String mailbox = HexFormat.of().formatHex(hash(email.toLowerCase(Locale.ROOT)));
        String[] keys = {"user:" + id, mailbox};
        if (requests.size() >= 10000) throw new BusinessException("请求较多，请稍后再试");
        for (String key : keys) {
            var times = requests.get(key);
            if (times != null && (times.size() >= 5 || times.peekLast() + RESEND_SECONDS > now)) {
                throw new BusinessException("验证码发送过于频繁，请稍后再试");
            }
        }
        for (String key : keys) requests.computeIfAbsent(key, k -> new ArrayDeque<>()).add(now);
        String code = String.format(Locale.ROOT, "%06d", random.nextInt(1_000_000));
        pending.put(id, new Challenge(hash(id + ":" + email + ":" + code), now + TTL_SECONDS, 5));
        return code;
    }

    synchronized void cancel(Long id) {
        pending.remove(id);
    }

    synchronized void consume(Long id, String email, String code) {
        Challenge c = pending.remove(id);
        if (c != null && c.expires > clock.instant().getEpochSecond()) {
            if (code != null && code.matches("[0-9]{6}")
                    && MessageDigest.isEqual(c.digest, hash(id + ":" + email + ":" + code))) return;
            if (c.remaining > 1) pending.put(id, new Challenge(c.digest, c.expires, c.remaining - 1));
        }
        throw new BusinessException("验证码错误或已失效");
    }
}
