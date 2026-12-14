package com.fast.system.config;

import com.fast.system.configure.JwtAuthenticationEntryPoint;
import com.fast.system.configure.JwtAuthenticationTokenFilter;
import com.fast.system.configure.PublicRateLimitFilter;
import com.fast.system.configure.TokenService;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
@EnableConfigurationProperties(PublicRateLimitFilter.Limits.class)
@RequiredArgsConstructor
public class SecurityConfig {
    private final JwtAuthenticationEntryPoint authenticationEntryPoint;
    private final JwtAuthenticationTokenFilter authenticationTokenFilter;
    private final TokenService tokenService;

    @Bean
    protected SecurityFilterChain filterChain(HttpSecurity http, PublicRateLimitFilter.Limits limits) throws Exception {
        return http.cors(Customizer.withDefaults())
                .csrf(AbstractHttpConfigurer::disable)
                .headers(h -> h.frameOptions(frame -> frame.sameOrigin()))
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .exceptionHandling(e -> e.authenticationEntryPoint(authenticationEntryPoint)
                        .accessDeniedHandler((request, response, denied) -> {
                            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
                            response.setContentType("application/json;charset=UTF-8");
                            response.getWriter().write("{\"code\":403,\"msg\":\"无权执行该操作\"}");
                        }))
                .authorizeHttpRequests(req -> req
                        .dispatcherTypeMatchers(DispatcherType.ASYNC).permitAll()
                        .requestMatchers("/login", "/register", "/wx-login", "/profile/**", "/ai/chat",
                                "/content/notice/selectNoticeList", "/content/notice/selectNoticeByNoticeId/**",
                                "/content/category/selectCategoryAll", "/item/item/selectItemList",
                                "/item/item/selectItemByItemId/**", "/item/item/selectItemStats",
                                "/item/item/increaseViews/**").permitAll()
                        .requestMatchers("/system/user/profile", "/system/user/profile/**",
                                "/system/menu/getRouters", "/system/user/selectUserByUserId/**",
                                "/message/message/selectMyConversationList", "/message/message/selectConversation",
                                "/message/message/sendMessage").authenticated()
                        .requestMatchers("/system/**", "/content/**", "/dashboard/**", "/message/**",
                                "/item/item/deleteItemByItemIds/**").hasRole("ADMIN")
                        .anyRequest().authenticated())
                .logout(logout -> logout.logoutUrl("/logout")
                        .logoutSuccessHandler((request, response, authentication) -> {
                            tokenService.logout(request);
                            response.setStatus(HttpServletResponse.SC_OK);
                        }))
                .addFilterBefore(authenticationTokenFilter, UsernamePasswordAuthenticationFilter.class)
                .addFilterBefore(new PublicRateLimitFilter(limits), JwtAuthenticationTokenFilter.class)
                .build();
    }
}
