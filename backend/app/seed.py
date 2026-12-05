from .auth import password_hash
from .db import connect


DEMO_USERS = (
    ("chen", "小陈", "CampusChen!2026"),
    ("li", "小李", "CampusLi!2026"),
)


def main():
    rows = [(username, name, password_hash.hash(password)) for username, name, password in DEMO_USERS]
    with connect() as db, db.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO users (username, display_name, password_hash) VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE id = id
            """,
            rows,
        )
        db.commit()
    print("Demo accounts available: chen, li")


if __name__ == "__main__":
    main()
