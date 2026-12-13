package com.fast.system.configure;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** 单实例撤销记录，只保留令牌编号和时间，不保存令牌本身。 */
@Component
public final class TokenRevocations {
    private final Map<String, Long> logouts = new ConcurrentHashMap<>();
    private final Map<Long, Long> passwordChanges = new ConcurrentHashMap<>();
    private final long lifetime;

    public TokenRevocations(@Value("${token.expireTime}") long minutes) {
        this.lifetime = minutes * 60_000L;
    }

    public void logout(String id, long expires) {
        prune();
        logouts.put(id, expires);
    }

    public void revokeUser(Long userId) {
        prune();
        passwordChanges.put(userId, System.currentTimeMillis());
    }

    public boolean revoked(String id, Long userId, long issued) {
        return logouts.containsKey(id) || issued <= passwordChanges.getOrDefault(userId, 0L);
    }

    private void prune() {
        long now = System.currentTimeMillis();
        logouts.values().removeIf(t -> t <= now);
        passwordChanges.values().removeIf(t -> t + lifetime <= now);
    }
}
