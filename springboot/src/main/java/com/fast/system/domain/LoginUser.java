package com.fast.system.domain;

import com.fast.system.constants.RoleIdConstants;
import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Getter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

import java.util.Collection;
import java.util.List;

@Getter
public final class LoginUser implements UserDetails {
    private final Long userId;
    private final String username;
    @JsonIgnore
    private final transient String wxOpenId;
    private final boolean admin;

    public LoginUser(User user) {
        userId = user.getUserId();
        username = user.getUserName();
        wxOpenId = user.getWxOpenId();
        admin = RoleIdConstants.ADMIN_ROLE_ID.equals(user.getRoleId());
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return List.of(new SimpleGrantedAuthority(admin ? "ROLE_ADMIN" : "ROLE_USER"));
    }

    @JsonIgnore
    @Override
    public String getPassword() {
        return null;
    }
}
