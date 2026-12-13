import com.fast.system.config.PasswordConfig;
import com.fast.system.service.UserPasswords;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.regex.Pattern;

/** 应用启动时不会执行。默认只检查，写入时须再次指定目标库名。仅连接回环地址，不读 .env。 */
public final class PasswordMigration {
    private static final Pattern NAME = Pattern.compile("[a-zA-Z0-9_ -]+");
    private static final Pattern OTHER_DIGEST = Pattern.compile("(?i)[0-9a-f]{32,128}");

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) throw new IllegalArgumentException();
        return value;
    }

    public static void main(String[] args) {
        try {
            String db = required("MIGRATION_DB_NAME");
            String port = required("MIGRATION_DB_PORT");
            if (!NAME.matcher(db).matches() || !port.matches("[0-9]{1,5}")) {
                throw new IllegalArgumentException();
            }
            boolean apply = args.length == 1 && args[0].equals("--apply=" + db);
            if (args.length != 0 && !apply) throw new IllegalArgumentException();
            String url = "jdbc:mysql://127.0.0.1:" + port + "/" + db.replace(" ", "%20") + "?characterEncoding=UTF-8";
            try (Connection connection = DriverManager.getConnection(url, required("MIGRATION_DB_USERNAME"),
                    required("MIGRATION_DB_PASSWORD"))) {
                try (var identity = connection.createStatement();
                     var current = identity.executeQuery("SELECT DATABASE(), @@lower_case_table_names")) {
                    if (!current.next()) throw new SQLException();
                    String catalog = current.getString(1);
                    if (!db.equals(catalog) && !(current.getInt(2) == 1 && db.equalsIgnoreCase(catalog))) {
                        throw new SQLException();
                    }
                }
                migrate(connection, apply);
            }
        } catch (IllegalArgumentException e) {
            System.err.println("请检查 MIGRATION_DB_* 环境变量和写入参数");
            System.exit(2);
        } catch (Exception e) {
            System.err.println("迁移未完成，请核实连接、权限、事务及异常密码格式。请勿打印密码或 SQL 参数");
            System.exit(1);
        }
    }

    private static void migrate(Connection connection, boolean apply) throws SQLException {
        UserPasswords passwords = new UserPasswords(new PasswordConfig().passwordEncoder());
        connection.setReadOnly(!apply);
        connection.setAutoCommit(false);
        int existing = 0;
        int legacy = 0;
        String query = "SELECT user_id, password FROM `user` ORDER BY user_id" + (apply ? " FOR UPDATE" : "");
        try (var select = connection.prepareStatement(query);
             var update = connection.prepareStatement("UPDATE `user` SET password=? WHERE user_id=?");
             var rows = select.executeQuery()) {
            while (rows.next()) {
                String value = rows.getString(2);
                if (UserPasswords.isBcrypt(value)) {
                    existing++;
                    continue;
                }
                if (value == null || value.startsWith("$") || value.startsWith("{")
                        || OTHER_DIGEST.matcher(value).matches()) throw new SQLException();
                String encoded = passwords.encode(value);
                if (!passwords.matches(value, encoded)) throw new SQLException();
                legacy++;
                if (apply) {
                    update.setString(1, encoded);
                    update.setLong(2, rows.getLong(1));
                    // SELECT FOR UPDATE 已锁定该用户，无需将旧明文作为 SQL 参数传回数据库。
                    if (update.executeUpdate() != 1) throw new SQLException();
                }
            }
            if (apply) connection.commit();
            else connection.rollback();
        } catch (RuntimeException | SQLException e) {
            connection.rollback();
            throw e;
        }
        System.out.printf("mode=%s bcrypt=%d legacy=%d%n", apply ? "apply" : "check", existing, legacy);
    }
}
