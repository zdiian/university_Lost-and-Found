package com.fast.system.configure;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Pattern;

public final class PublicRateLimitFilter extends OncePerRequestFilter {
    @ConfigurationProperties("security.rate-limit")
    public record Limits(boolean enabled, int authPerMinute, int aiPerMinute,
                         int uploadPerMinute, int viewsPerMinute) {}

    private enum Group { AUTH, AI, UPLOAD, VIEWS }
    private record Key(Group group, String address) {}
    private record Bucket(long start, AtomicInteger count) {}

    private static final long MINUTE = TimeUnit.MINUTES.toNanos(1);
    private static final int CAPACITY = 50_000;
    private static final Pattern IP_LITERAL = Pattern.compile(
            "(?:[0-9]{1,3}\\.){3}[0-9]{1,3}|[0-9a-fA-F.]*:[0-9a-fA-F:.]+");
    private final ConcurrentHashMap<Key, Bucket> buckets = new ConcurrentHashMap<>();
    private final Limits limits;
    private volatile long lastCleanup = System.nanoTime();

    public PublicRateLimitFilter(Limits limits) {
        this.limits = limits;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        Group group = limits.enabled() ? group(request.getServletPath()) : null;
        if (group == null || "OPTIONS".equals(request.getMethod()) || allow(new Key(group, address(request)))) {
            chain.doFilter(request, response);
            return;
        }
        response.setStatus(429);
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().write("{\"code\":429,\"msg\":\"请求过于频繁，请稍后再试\"}");
    }

    private Group group(String path) {
        return switch (path) {
            case "/login", "/register", "/wx-login" -> Group.AUTH;
            case "/ai/chat" -> Group.AI;
            case "/file/upload", "/system/user/profile/avatar" -> Group.UPLOAD;
            default -> path.startsWith("/item/item/increaseViews/") ? Group.VIEWS : null;
        };
    }

    private boolean allow(Key key) {
        int limit = switch (key.group()) {
            case AUTH -> limits.authPerMinute();
            case AI -> limits.aiPerMinute();
            case UPLOAD -> limits.uploadPerMinute();
            case VIEWS -> limits.viewsPerMinute();
        };
        long now = System.nanoTime();
        Bucket bucket = buckets.get(key);
        if (bucket == null || now - bucket.start() >= MINUTE || now - lastCleanup >= MINUTE) {
            bucket = acquire(key);
        }
        return bucket != null && bucket.count().incrementAndGet() <= limit;
    }

    // 仅建桶、换窗和定期清理加锁。已满时拒绝新键，保留已有计数。
    private synchronized Bucket acquire(Key key) {
        long now = System.nanoTime();
        if (now - lastCleanup >= MINUTE) {
            buckets.values().removeIf(bucket -> now - bucket.start() >= MINUTE);
            lastCleanup = now;
        }
        Bucket bucket = buckets.get(key);
        if (bucket == null && buckets.size() >= CAPACITY) return null;
        if (bucket == null || now - bucket.start() >= MINUTE) {
            bucket = new Bucket(now, new AtomicInteger());
            buckets.put(key, bucket);
        }
        return bucket;
    }

    private static String address(HttpServletRequest request) {
        String remote = request.getRemoteAddr();
        if (!"127.0.0.1".equals(remote) && !"::1".equals(remote) && !"0:0:0:0:0:0:0:1".equals(remote)) {
            return remote;
        }
        String real = literal(request.getHeader("X-Real-IP"));
        if (real != null) return real;
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded == null) return remote;
        int comma = forwarded.indexOf(',');
        String first = literal(comma < 0 ? forwarded : forwarded.substring(0, comma));
        return first == null ? remote : first;
    }

    private static String literal(String value) {
        if (value == null) return null;
        value = value.strip();
        if (value.length() > 45 || !IP_LITERAL.matcher(value).matches()) return null;
        try {
            return InetAddress.getByName(value).getHostAddress();
        } catch (UnknownHostException invalid) {
            return null;
        }
    }
}
