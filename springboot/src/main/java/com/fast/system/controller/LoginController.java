package com.fast.system.controller;

import com.fast.system.configure.TokenService;
import com.fast.system.domain.AjaxResult;
import com.fast.system.domain.LoginBody;
import com.fast.system.domain.User;
import com.fast.system.service.IUserService;
import com.fast.system.utils.SecurityUtils;
import jakarta.annotation.Resource;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * 登录验证
 */
@RestController
public class LoginController extends BaseController {
    @Resource
    private IUserService userService;

    @Resource
    private TokenService tokenService;

    /**
     * 登录接口
     */
    @PostMapping("/login")
    public AjaxResult login(@RequestBody LoginBody loginBody) {

        if (loginBody.getUserName() == null || loginBody.getUserName().isBlank()) {
            return error("用户名不能为空");
        }
        User user = userService.authenticate(loginBody.getUserName(), loginBody.getPassword());
        return success().put("token", tokenService.createToken(user.getUserId()));
    }

    /**
     * 获取当前用户信息
     */
    @GetMapping("/getInfo")
    public AjaxResult getInfo() {
        //步骤1: 获取当前登录用户的用户ID
        Long userId = SecurityUtils.getUserId();
        //步骤2: 根据用户ID查询用户信息
        User user = userService.selectUserByUserId(userId);
        //步骤3: 返回用户信息
        return success(user);
    }

}
