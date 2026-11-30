# -*- coding: utf-8 -*-
"""storage.py — память агента TokBuddy (SQLite).
Таблицы соответствуют ER-диаграмме из ДЗ 1: USERS, IDEAS, SCRIPTS, CALENDAR, METRICS.
"""
import os
import sqlite3
import datetime

DB_PATH = os.getenv("DB_PATH", "tokbuddy.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT UNIQUE NOT NULL,
            name TEXT,
            niche TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS ideas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL,
            niche TEXT,
            status TEXT NOT NULL DEFAULT 'proposed', -- proposed/approved/published
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS scripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idea_id INTEGER UNIQUE NOT NULL REFERENCES ideas(id),
            hook TEXT,
            body TEXT,
            cta TEXT,
            duration_sec INTEGER
        );
        CREATE TABLE IF NOT EXISTS calendar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idea_id INTEGER UNIQUE NOT NULL REFERENCES ideas(id),
            platform TEXT DEFAULT 'tiktok',
            planned_time TEXT,
            published INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idea_id INTEGER NOT NULL REFERENCES ideas(id),
            views INTEGER, likes INTEGER, comments INTEGER,
            collected_at TEXT
        );
        """)


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def ensure_user(chat_id, name=""):
    with get_conn() as c:
        cur = c.execute("SELECT id FROM users WHERE chat_id=?", (str(chat_id),))
        row = cur.fetchone()
        if row:
            return row[0]
        cur = c.execute("INSERT INTO users(chat_id, name, created_at) VALUES(?,?,?)",
                        (str(chat_id), name, _now()))
        return cur.lastrowid


def set_niche(chat_id, niche):
    with get_conn() as c:
        c.execute("UPDATE users SET niche=? WHERE chat_id=?", (niche, str(chat_id)))


def get_niche(chat_id):
    with get_conn() as c:
        row = c.execute("SELECT niche FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        return row[0] if row else None


def add_idea(user_id, title, niche=""):
    with get_conn() as c:
        cur = c.execute("INSERT INTO ideas(user_id, title, niche, status, created_at) VALUES(?,?,?,?,?)",
                        (user_id, title, niche, "proposed", _now()))
        return cur.lastrowid


def list_ideas(user_id):
    with get_conn() as c:
        return c.execute(
            "SELECT id, title, status FROM ideas WHERE user_id=? ORDER BY id", (user_id,)).fetchall()


def get_idea(user_id, num):
    """num — порядковый номер в списке (начиная с 1)."""
    with get_conn() as c:
        rows = c.execute(
            "SELECT id, title, status FROM ideas WHERE user_id=? ORDER BY id", (user_id,)).fetchall()
    if 1 <= num <= len(rows):
        return rows[num - 1]
    return None


def approve_idea(idea_id):
    with get_conn() as c:
        c.execute("UPDATE ideas SET status='approved' WHERE id=?", (idea_id,))


def save_script(idea_id, hook, body, cta, duration=30):
    with get_conn() as c:
        c.execute("""INSERT INTO scripts(idea_id, hook, body, cta, duration_sec)
                     VALUES(?,?,?,?,?)
                     ON CONFLICT(idea_id) DO UPDATE SET hook=?, body=?, cta=?, duration_sec=?""",
                  (idea_id, hook, body, cta, duration, hook, body, cta, duration))


def get_script(idea_id):
    with get_conn() as c:
        return c.execute(
            "SELECT hook, body, cta FROM scripts WHERE idea_id=?", (idea_id,)).fetchone()


def plan_publication(idea_id, planned_time):
    with get_conn() as c:
        c.execute("""INSERT INTO calendar(idea_id, platform, planned_time, published)
                     VALUES(?,?,?,0)
                     ON CONFLICT(idea_id) DO UPDATE SET planned_time=?""",
                  (idea_id, "tiktok", planned_time, planned_time))


def save_description(idea_id, description, hashtags):
    with get_conn() as c:
        c.execute("""INSERT INTO scripts(idea_id, hook, body, cta, duration_sec)
                     VALUES(?,?,?,?,30)
                     ON CONFLICT(idea_id) DO UPDATE SET body=body, cta=cta, duration_sec=duration_sec""",
                  (idea_id, "", description, hashtags))


def publish_idea(idea_id):
    with get_conn() as c:
        c.execute("UPDATE ideas SET status='published' WHERE id=?", (idea_id,))
        c.execute("UPDATE calendar SET published=1 WHERE idea_id=?", (idea_id,))


def save_metrics(idea_id, views, likes, comments):
    with get_conn() as c:
        c.execute("INSERT INTO metrics(idea_id, views, likes, comments, collected_at) VALUES(?,?,?,?,?)",
                  (idea_id, views, likes, comments, _now()))


def get_metrics(idea_id):
    with get_conn() as c:
        return c.execute("""SELECT views, likes, comments, collected_at FROM metrics
                            WHERE idea_id=? ORDER BY id DESC LIMIT 1""", (idea_id,)).fetchone()


def weekly_report(user_id):
    """Агрегированная статистика по опубликованным идеям пользователя."""
    with get_conn() as c:
        rows = c.execute("""
            SELECT i.id, i.title, COALESCE(MAX(m.views),0), COALESCE(MAX(m.likes),0),
                   COALESCE(MAX(m.comments),0)
            FROM ideas i
            LEFT JOIN metrics m ON m.idea_id = i.id
            WHERE i.user_id=? AND i.status='published'
            GROUP BY i.id, i.title
            ORDER BY i.id
        """, (user_id,)).fetchall()
    return rows
