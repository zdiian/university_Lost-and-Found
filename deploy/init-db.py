from pathlib import Path

from app.db import connect
from app.seed import main as seed_users


def migrate():
    migrations = Path(__file__).with_name("migrations")
    with connect() as db, db.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename VARCHAR(255) PRIMARY KEY,
                applied_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        for file in sorted(migrations.glob("*.sql")):
            cursor.execute("SELECT 1 FROM schema_migrations WHERE filename = %s", (file.name,))
            if cursor.fetchone():
                continue
            cursor.execute(file.read_text(encoding="utf-8"))
            while cursor.nextset():
                pass
            cursor.execute("INSERT INTO schema_migrations (filename) VALUES (%s)", (file.name,))
            db.commit()
            print(f"Applied {file.name}")


if __name__ == "__main__":
    migrate()
    seed_users()
