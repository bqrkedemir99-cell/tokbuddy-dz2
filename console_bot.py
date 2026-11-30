# -*- coding: utf-8 -*-
"""
TokBuddy — консольная версия агента.
Работает полностью офлайн: не требует Telegram, токенов и интернета.
Навыки агента соответствуют графу навыков из ДЗ 1.

Запуск:  python console_bot.py
Команды: /help /idea /script /plan /desc /list /done /report /exit
"""

import os
import random
import sqlite3
import sys
from datetime import datetime

DB_FILE = "tokbuddy.db"

# ---------------------------- БАЗА ДАННЫХ ----------------------------

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id TEXT UNIQUE,
        name TEXT,
        niche TEXT
    );
    CREATE TABLE IF NOT EXISTS ideas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        title TEXT,
        hook TEXT,
        status TEXT DEFAULT 'new',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS scripts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER,
        hook TEXT,
        body TEXT,
        cta TEXT
    );
    CREATE TABLE IF NOT EXISTS calendar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER,
        planned_time TEXT,
        published INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER,
        views INTEGER,
        likes INTEGER,
        comments INTEGER,
        collected_at TEXT
    );
    """)
    conn.commit()
    conn.close()

def get_user():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE chat_id = ?", ("console",))
    row = c.fetchone()
    if row is None:
        c.execute("INSERT INTO users (chat_id, name, niche) VALUES (?, ?, ?)",
                  ("console", "Автор", ""))
        conn.commit()
        user_id = c.lastrowid
    else:
        user_id = row[0]
    conn.close()
    return user_id

# ---------------------------- НАВЫК 1: ИДЕИ ----------------------------

TREND_TEMPLATES = [
    ("Быстрый рецепт \"{topic}\" за 1 минуту",
     "Стоп! Вы готовите {topic} неправильно — вот лайфхак, который всё меняет"),
    ("3 ошибки при приготовлении {topic}",
     "Если вы делаете это с {topic} — остановитесь, вы портите десерт"),
    ("{topic}: до и после",
     "Никто не верит, что это {topic} — смотрите трансформацию"),
    ("Секретный ингредиент для {topic}",
     "Добавьте в {topic} ЭТО — и гости не поверят, что это домашнее"),
    ("Тест популярных рецептов {topic}",
     "Проверил(а) самый вирусный рецепт {topic} из TikTok — результат шокировал"),
]

def skill_generate_ideas(user_id, niche):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO users (id, chat_id, name, niche) VALUES (?, ?, ?, ?) "
              "ON CONFLICT(id) DO UPDATE SET niche = excluded.niche",
              (user_id, "console", "Автор", niche))
    picks = random.sample(TREND_TEMPLATES, 5)
    ids = []
    for title, hook in picks:
        t = title.replace("{topic}", niche)
        h = hook.replace("{topic}", niche)
        c.execute("INSERT INTO ideas (user_id, title, hook, status, created_at) "
                  "VALUES (?, ?, ?, 'new', ?)",
                  (user_id, t, h, datetime.now().isoformat(timespec="seconds")))
        ids.append(c.lastrowid)
    conn.commit()
    conn.close()
    lines = ["\n🧠 Агент TokBuddy — 5 идей для ниши «%s»:\n" % niche]
    for i, (iid, (title, hook)) in enumerate(zip(ids, picks), 1):
        t = title.replace("{topic}", niche)
        h = hook.replace("{topic}", niche)
        lines.append("%d. %s" % (i, t))
        lines.append("   Хук: «%s»\n" % h)
    lines.append("Выберите идею: /script <номер>")
    return "\n".join(lines)

def get_idea(user_id, num):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM ideas WHERE user_id = ? ORDER BY id", (user_id,))
    rows = c.fetchall()
    conn.close()
    if 1 <= num <= len(rows):
        return rows[num - 1][0]
    return None

# ---------------------------- НАВЫК 2: СЦЕНАРИЙ ----------------------------

def skill_write_script(idea_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT title, hook, status FROM ideas WHERE id = ?", (idea_id,))
    row = c.fetchone()
    if row is None:
        conn.close()
        return "Идея не найдена. Сначала /idea <ниша>."
    title, hook, status = row
    c.execute("DELETE FROM scripts WHERE idea_id = ?", (idea_id,))
    c.execute("INSERT INTO scripts (idea_id, hook, body, cta) VALUES (?, ?, ?, ?)", (
        idea_id,
        hook,
        "1. Крупный план: продукт и текст на экране «%s»\n"
        "2. Быстрая нарезка: 3 ключевых шага приготовления\n"
        "3. Финальный кадр: результат крупным планом, нарезка\n"
        "Текст для озвучки: короткий, 2-3 предложения на шаг." % title,
        "«Сохрани, чтобы не потерять, и подпишись — дальше ещё лучше!»",
    ))
    c.execute("UPDATE ideas SET status = 'script_ready' WHERE id = ?", (idea_id,))
    conn.commit()
    conn.close()
    return ("\n📝 Сценарий готов для: «%s»\n\n"
            "⏱ Хук (0-2 сек):\n«%s»\n\n"
            "🎬 Основа:\n1. Крупный план: продукт и текст на экране\n"
            "2. Быстрая нарезка: 3 ключевых шага\n"
            "3. Финальный кадр: результат крупным планом\n\n"
            "📣 CTA:\n«Сохрани, чтобы не потерять, и подпишись!»\n\n"
            "Следующий шаг: /plan %d <время>" % (title, hook, idea_id))

# ---------------------------- НАВЫК 3: КАЛЕНДАРЬ ----------------------------

def skill_plan_post(idea_id, time_str):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM ideas WHERE id = ?", (idea_id,))
    if c.fetchone() is None:
        conn.close()
        return "Идея не найдена. Сначала /script <номер>."
    c.execute("DELETE FROM calendar WHERE idea_id = ?", (idea_id,))
    c.execute("INSERT INTO calendar (idea_id, planned_time) VALUES (?, ?)",
              (idea_id, time_str))
    c.execute("UPDATE ideas SET status = 'planned' WHERE id = ?", (idea_id,))
    conn.commit()
    conn.close()
    return "\n🗓 Публикация запланирована на %s. Не забудьте напоминание в телефоне!" % time_str

# ---------------------------- НАВЫК 4: ОПИСАНИЕ ----------------------------

TAGS = ["#рецепты", "#десерты", "#домашняякухня", "#лайфхак", "#вкусно",
        "#готовимдома", "#tiktokfood", "#foodtok", "#минутныйрецепт", "#простыерецепты"]

def skill_make_description(idea_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT title FROM ideas WHERE id = ?", (idea_id,))
    row = c.fetchone()
    conn.close()
    if row is None:
        return "Идея не найдена. Сначала /script <номер>."
    title = row[0]
    tags = " ".join(random.sample(TAGS, 6))
    return ("\n📋 Описание:\n«%s — проще, чем кажется! Сохраняй рецепт 👆»\n\n"
            "🏷 Хештеги:\n%s" % (title, tags))

# ---------------------------- НАВЫК 5: МЕТРИКИ ----------------------------

def skill_done(idea_id, views, likes, comments):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM ideas WHERE id = ?", (idea_id,))
    if c.fetchone() is None:
        conn.close()
        return "Идея не найдена."
    c.execute("INSERT INTO metrics (idea_id, views, likes, comments, collected_at) "
              "VALUES (?, ?, ?, ?, ?)",
              (idea_id, views, likes, comments, datetime.now().isoformat(timespec="seconds")))
    c.execute("UPDATE calendar SET published = 1 WHERE idea_id = ?", (idea_id,))
    c.execute("UPDATE ideas SET status = 'published' WHERE id = ?", (idea_id,))
    conn.commit()
    conn.close()
    return ("\n✅ Метрики сохранены: просмотры %d, лайки %d, комментарии %d.\n"
            "Ролик отмечен как опубликованный." % (views, likes, comments))

# ---------------------------- НАВЫК 6: ОТЧЁТ ----------------------------

def skill_report(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""SELECT i.title, m.views, m.likes, m.comments
                 FROM metrics m JOIN ideas i ON i.id = m.idea_id
                 ORDER BY m.views DESC""")
    rows = c.fetchall()
    conn.close()
    if not rows:
        return ("\n📊 Отчёт пока пуст: нет сохранённых метрик.\n"
                "Внесите данные: /done <номер> <просмотры> <лайки> <комментарии>")
    lines = ["\n📊 Еженедельный отчёт TokBuddy\n", "Топ-3 ролика за неделю:"]
    for i, (title, v, l, cm) in enumerate(rows[:3], 1):
        er = (l + cm) / max(v, 1) * 100
        lines.append("%d. %s — %d просмотров, %d лайков (ER %.1f%%)"
                     % (i, title, v, l, er))
    best = rows[0][0]
    lines.append("")
    lines.append("💡 Рекомендация агента: «%s» зашёл лучше всех — сделай продолжение "
                 "этого формата и снимай в то же время (пик активности 19:00)." % best)
    return "\n".join(lines)

def skill_list(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, title, status FROM ideas WHERE user_id = ? ORDER BY id",
              (user_id,))
    rows = c.fetchall()
    conn.close()
    if not rows:
        return "\nПока нет идей. Начните с /idea <ниша>."
    lines = ["\n🗂 Идеи:"]
    for iid, title, status in rows:
        lines.append("%d. %s — %s" % (iid, title, status))
    return "\n".join(lines)

# ---------------------------- ЦИКЛ ОБЩЕНИЯ ----------------------------

HELP = """
Команды агента TokBuddy:
  /idea <ниша>                          — навык 1: сгенерировать 5 идей
  /script <номер>                       — навык 2: написать сценарий
  /plan <номер> <время, напр. 19:00>    — навык 3: запланировать публикацию
  /desc <номер>                         — навык 4: описание и хештеги
  /done <номер> <просм> <лайки> <комм>  — навык 5: сохранить метрики
  /list                                 — список идей и статусы
  /report                               — навык 6: еженедельный отчёт
  /exit                                 — выход
"""

def main():
    init_db()
    user_id = get_user()
    print("TokBuddy консольная версия 🤖")
    print("Введите команду (/help — список) или /exit для выхода.")
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nДо встречи!")
            break
        if not raw:
            continue
        parts = raw.split()
        cmd = parts[0].lower()
        args = parts[1:]
        if cmd == "/exit":
            print("До встречи!")
            break
        elif cmd == "/help":
            print(HELP)
        elif cmd == "/idea":
            if not args:
                print("Укажите нишу: /idea домашние десерты")
            else:
                print(skill_generate_ideas(user_id, " ".join(args)))
        elif cmd == "/script":
            try:
                idea = get_idea(user_id, int(args[0]))
                print(skill_write_script(idea) if idea else "\nНет идеи с таким номером.")
            except (IndexError, ValueError):
                print("Формат: /script 1")
        elif cmd == "/plan":
            try:
                idea = get_idea(user_id, int(args[0]))
                if idea and len(args) >= 2:
                    print(skill_plan_post(idea, args[1]))
                else:
                    print("Формат: /plan 1 19:00")
            except (IndexError, ValueError):
                print("Формат: /plan 1 19:00")
        elif cmd == "/desc":
            try:
                idea = get_idea(user_id, int(args[0]))
                print(skill_make_description(idea) if idea else "\nНет идеи с таким номером.")
            except (IndexError, ValueError):
                print("Формат: /desc 1")
        elif cmd == "/done":
            try:
                idea = get_idea(user_id, int(args[0]))
                if idea and len(args) >= 4:
                    print(skill_done(idea, int(args[1]), int(args[2]), int(args[3])))
                else:
                    print("Формат: /done 1 15200 830 41")
            except (IndexError, ValueError):
                print("Формат: /done 1 15200 830 41")
        elif cmd == "/list":
            print(skill_list(user_id))
        elif cmd == "/report":
            print(skill_report(user_id))
        else:
            print("Неизвестная команда. /help — список команд.")

if __name__ == "__main__":
    main()
