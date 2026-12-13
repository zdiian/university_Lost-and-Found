package com.fast.system.exception;

import com.fast.system.domain.AjaxResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.http.HttpStatus;

@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(BusinessException.class)
    public AjaxResult handleBusiness(BusinessException e) {
        return AjaxResult.error(e.getMessage());
    }

    @ExceptionHandler(DuplicateKeyException.class)
    public AjaxResult handleDuplicate() {
        return AjaxResult.error("记录已存在，请检查后再试");
    }

    @ExceptionHandler(AccessDeniedException.class)
    @ResponseStatus(HttpStatus.FORBIDDEN)
    public AjaxResult denied() {
        return AjaxResult.error(403, "无权执行该操作");
    }

    @ExceptionHandler(Exception.class)
    public AjaxResult handleException(Exception e) {
        log.warn("请求处理失败，异常类型 {}", e.getClass().getSimpleName());
        return AjaxResult.error("请求处理失败，请检查输入或稍后重试");
    }
}
