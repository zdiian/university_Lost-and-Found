package com.fast.system.configure;

import com.fast.system.domain.LoginUser;
import com.fast.system.domain.User;
import com.fast.system.service.IUserService;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.util.Date;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Component
public class TokenService {
    private final Key key;
    private final String header;
    private final long lifetime;
    private final IUserService users;
    private final TokenRevocations revocations;

    public TokenService(@Value("${token.header}") String header, @Value("${token.secret}") String secret,
                        @Value("${token.expireTime}") long minutes, IUserService users, TokenRevocations revocations) {
        this.header = header;
        this.key = Keys.hmacShaKeyFor(secret.getBytes(StandardCharsets.UTF_8));
        this.lifetime = TimeUnit.MINUTES.toMillis(minutes);
        this.users = users;
        this.revocations = revocations;
    }

    public String createToken(Long userId) {
        long now = System.currentTimeMillis();
        return Jwts.builder()
                .setSubject(userId.toString())
                .setId(UUID.randomUUID().toString())
                .setIssuedAt(new Date(now))
                .claim("issuedMs", now)
                .setExpiration(new Date(now + lifetime))
                .signWith(key)
                .compact();
    }

    private Claims verified(HttpServletRequest request) {
        String token = request.getHeader(header);
        if (!StringUtils.hasText(token)) return null;
        if (token.startsWith("Bearer ")) token = token.substring(7);
        try {
            Claims claims = Jwts.parserBuilder().setSigningKey(key).build().parseClaimsJws(token).getBody();
            if (claims.getExpiration() == null || claims.getId() == null || claims.getSubject() == null
                    || claims.get("issuedMs", Long.class) == null) return null;
            return claims;
        } catch (JwtException | IllegalArgumentException ignored) {
            return null;
        }
    }

    public LoginUser getLoginUser(HttpServletRequest request) {
        Claims claims = verified(request);
        if (claims == null) return null;
        Long id = Long.valueOf(claims.getSubject());
        if (revocations.revoked(claims.getId(), id, claims.get("issuedMs", Long.class))) return null;
        // 每次都读取最新角色，删除用户或撤销管理权限后立即生效。
        User user = users.selectUserByUserId(id);
        return user == null ? null : new LoginUser(user);
    }

    public void logout(HttpServletRequest request) {
        Claims claims = verified(request);
        if (claims != null) revocations.logout(claims.getId(), claims.getExpiration().getTime());
    }
}
