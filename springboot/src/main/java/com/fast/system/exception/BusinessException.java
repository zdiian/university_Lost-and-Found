package com.fast.system.exception;

/** 只接受可直接展示给用户的固定业务提示。 */
public final class BusinessException extends RuntimeException {
    public BusinessException(String message) {
        super(message);
    }
}
