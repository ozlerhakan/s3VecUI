import sqlite3

from . import config

SCHEMA = """
create table if not exists users (
  id integer primary key autoincrement,
  username text unique not null,
  password_hash text not null,
  created_at text not null default (datetime('now'))
);
create table if not exists console_history (
  id integer primary key autoincrement,
  user_id integer not null references users(id) on delete cascade,
  op text not null,
  params text not null,
  status integer,
  created_at text not null default (datetime('now'))
);
"""
HISTORY_LIMIT = 10


def connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    with connect() as conn:
        conn.executescript(SCHEMA)


def get_user(user_id):
    with connect() as conn:
        return conn.execute("select * from users where id = ?", (user_id,)).fetchone()


def get_user_by_name(username):
    with connect() as conn:
        return conn.execute("select * from users where username = ?", (username,)).fetchone()


def create_user(username, password_hash):
    with connect() as conn:
        cur = conn.execute(
            "insert into users (username, password_hash) values (?, ?)", (username, password_hash)
        )
        return cur.lastrowid


def user_count():
    with connect() as conn:
        return conn.execute("select count(*) from users").fetchone()[0]


def add_history(user_id, op, params, status):
    with connect() as conn:
        conn.execute(
            "delete from console_history where user_id = ? and op = ? and params = ?",
            (user_id, op, params),
        )
        conn.execute(
            "insert into console_history (user_id, op, params, status) values (?, ?, ?, ?)",
            (user_id, op, params, status),
        )
        conn.execute(
            "delete from console_history where user_id = ? and id not in "
            "(select id from console_history where user_id = ? order by id desc limit ?)",
            (user_id, user_id, HISTORY_LIMIT),
        )


def list_history(user_id):
    with connect() as conn:
        return conn.execute(
            "select * from console_history where user_id = ? order by id desc limit ?",
            (user_id, HISTORY_LIMIT),
        ).fetchall()


def get_history(user_id, history_id):
    with connect() as conn:
        return conn.execute(
            "select * from console_history where user_id = ? and id = ?", (user_id, history_id)
        ).fetchone()
