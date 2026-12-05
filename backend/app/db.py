import os
from contextlib import contextmanager

import mysql.connector


@contextmanager
def connect():
    with mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "campus_lost_found"),
        user=os.getenv("MYSQL_USER", "campus_lost_found"),
        password=os.environ["MYSQL_PASSWORD"],
        charset="utf8mb4",
        time_zone="+00:00",
        connection_timeout=5,
    ) as connection:
        yield connection


def get_db():
    with connect() as connection:
        yield connection
