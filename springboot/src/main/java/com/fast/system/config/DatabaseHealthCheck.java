package com.fast.system.config;

import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

@Component
public class DatabaseHealthCheck implements CommandLineRunner {
    private final DataSource dataSource;

    public DatabaseHealthCheck(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void run(String... args) {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.isValid(5)) throw new SQLException();
        } catch (SQLException e) {
            throw new IllegalStateException("无法连接数据库，请检查 MySQL 状态及 DB_* 配置");
        }
    }
}
