package com.fast.system.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fast.system.constants.RoleIdConstants;
import com.fast.system.domain.User;
import com.fast.system.exception.BusinessException;
import com.fast.system.mapper.UserMapper;
import com.fast.system.service.IUserService;
import com.fast.system.service.UserPasswords;
import com.fast.system.configure.TokenRevocations;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Arrays;
import java.util.List;

@Service
@RequiredArgsConstructor
public class UserServiceImpl implements IUserService {
    private final UserMapper userMapper;
    private final UserPasswords passwords;
    private final TokenRevocations revocations;

    @Override
    public User authenticate(String userName, String password) {
        User user = selectUserByUserName(userName);
        if (user == null || !passwords.matches(password, user.getPassword())) {
            throw new BusinessException("用户名或密码错误");
        }
        user.setPassword(null);
        return user;
    }

    @Override
    public User selectUserByUserName(String userName) {
        return userMapper.selectOne(new LambdaQueryWrapper<User>().eq(User::getUserName, userName));
    }

    @Override
    public User selectUserByUserId(Long userId) {
        return userMapper.selectUserByUserId(userId);
    }

    private void checkName(String name, Long id) {
        if (name == null || name.isBlank()) throw new BusinessException("用户名不能为空");
        if (userMapper.exists(new LambdaQueryWrapper<User>().eq(User::getUserName, name)
                .ne(id != null, User::getUserId, id))) {
            throw new BusinessException("用户名已存在，请更换用户名");
        }
    }

    @Override
    public boolean registerUser(User user) {
        user.setRoleId(RoleIdConstants.USER_ROLE_ID);
        return insertUser(user) > 0;
    }

    @Override
    public int insertUser(User user) {
        checkName(user.getUserName(), null);
        user.setUserId(null);
        user.setCreateTime(null);
        user.setPassword(passwords.encode(user.getPassword()));
        try {
            return userMapper.insert(user);
        } finally {
            user.setPassword(null);
        }
    }

    @Override
    public int updateUserAvatar(Long userId, String avatar) {
        return userMapper.update(null, new LambdaUpdateWrapper<User>()
                .set(User::getAvatar, avatar).eq(User::getUserId, userId));
    }

    @Override
    public int updateProfile(Long userId, User input) {
        // 客户端即使传了角色、用户 ID 或密码也不能借个人资料接口修改。
        User changes = new User();
        changes.setUserId(userId);
        if (input.getUserName() != null) {
            checkName(input.getUserName(), userId);
            changes.setUserName(input.getUserName());
        }
        if (input.getAvatar() != null && !input.getAvatar().isBlank()) changes.setAvatar(input.getAvatar());
        changes.setSex(input.getSex());
        if (changes.getUserName() == null && changes.getAvatar() == null && changes.getSex() == null) {
            throw new BusinessException("请填写要修改的资料");
        }
        return userMapper.updateById(changes);
    }

    @Override
    @Transactional
    public int updateUser(User user) {
        if (user.getUserId() == null) throw new BusinessException("缺少用户 ID");
        if (user.getUserName() != null) checkName(user.getUserName(), user.getUserId());
        user.setCreateTime(null);
        user.setWxOpenId(null);
        String password = user.getPassword();
        user.setPassword(null);
        boolean reset = password != null && !password.isEmpty();
        int rows = 0;
        if (user.getUserName() != null || user.getRoleId() != null || user.getAvatar() != null || user.getSex() != null) {
            rows = userMapper.updateById(user);
        }
        return reset ? resetUserPwd(user.getUserId(), password) : rows;
    }

    @Override
    public int changePassword(Long userId, String oldPassword, String newPassword) {
        User current = userMapper.selectById(userId);
        if (current == null || !passwords.matches(oldPassword, current.getPassword())) {
            throw new BusinessException("旧密码错误");
        }
        if (oldPassword.equals(newPassword)) throw new BusinessException("新密码不能与旧密码相同");
        return writePassword(userId, newPassword, current.getPassword());
    }

    @Override
    public int resetUserPwd(Long userId, String newPassword) {
        return writePassword(userId, newPassword, null);
    }

    private int writePassword(Long userId, String raw, String expected) {
        int rows = userMapper.update(null, new LambdaUpdateWrapper<User>()
                .eq(User::getUserId, userId)
                .eq(expected != null, User::getPassword, expected)
                .set(User::getPassword, passwords.encode(raw)));
        if (rows > 0) revocations.revokeUser(userId);
        return rows;
    }

    @Override
    public List<User> selectUserList(User user) {
        return userMapper.selectUserList(user);
    }

    @Override
    public Page<User> selectUserList(Page<User> page, User user) {
        return userMapper.selectUserList(page, user);
    }

    @Override
    public int deleteUserByUserIds(Long[] userIds) {
        return userMapper.deleteBatchIds(Arrays.asList(userIds));
    }

    @Override
    public User selectUserByWxOpenId(String wxOpenId) {
        return userMapper.selectOne(new LambdaQueryWrapper<User>()
                .select(User::getUserId, User::getUserName, User::getAvatar, User::getSex,
                        User::getRoleId, User::getCreateTime)
                .eq(User::getWxOpenId, wxOpenId));
    }
}
