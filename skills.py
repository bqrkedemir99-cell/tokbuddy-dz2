# -*- coding: utf-8 -*-
"""skills.py — навыки ИИ-агента TokBuddy.

Каждая функция — один навык из графа навыков (ДЗ 1):
тренды/идеи -> сценарий -> календарь -> описание -> метрики -> отчёт.
"""
from llm_client import get_llm
import storage

llm = get_llm()


def skill_ideas(chat_id, niche):
    """Навык 1-2: анализ трендов и генерация идей. Вход: ниша. Выход: 5 идей."""
    storage.ensure_user(chat_id)
    storage.set_niche(chat_id, niche)
    ideas = llm.generate_ideas(niche)
    user_id = storage.ensure_user(chat_id)
    nums = []
    for t in ideas:
        nums.append(storage.add_idea(user_id, t, niche))
    return ideas


def skill_script(chat_id, num):
    """Навык 3: сценарий (хук + основа + CTA). Вход: идея. Выход: сценарий."""
    user_id = storage.ensure_user(chat_id)
    idea = storage.get_idea(user_id, num)
    if not idea:
        return None, "Идея с таким номером не найдена. Посмотрите /list"
    idea_id, title, _ = idea
    script = llm.generate_script(title)
    hook = llm.generate_hook(title)
    storage.save_script(idea_id, hook, script, "Сохрани, чтобы не потерять!", 30)
    return {"idea_id": idea_id, "title": title, "hook": hook, "script": script}, None


def skill_plan(chat_id, num, time_str):
    """Навык 4: планирование публикации. Вход: идея + время. Выход: запись календаря."""
    user_id = storage.ensure_user(chat_id)
    idea = storage.get_idea(user_id, num)
    if not idea:
        return None, "Идея с таким номером не найдена. Посмотрите /list"
    storage.approve_idea(idea[0])
    storage.plan_publication(idea[0], time_str)
    return {"title": idea[1], "time": time_str}, None


def skill_desc(chat_id, num):
    """Навык 5: описание и хештеги. Вход: идея. Выход: текст описания + теги."""
    user_id = storage.ensure_user(chat_id)
    idea = storage.get_idea(user_id, num)
    if not idea:
        return None, "Идея с таким номером не найдена. Посмотрите /list"
    niche = storage.get_niche(chat_id) or "рецепты"
    desc = llm.generate_description(idea[1], niche)
    return {"title": idea[1], "desc": desc}, None


def skill_done(chat_id, num, views, likes, comments):
    """Навык 6 (часть 1): фиксация публикации и метрик. Вход: цифры. Выход: запись в БД."""
    user_id = storage.ensure_user(chat_id)
    idea = storage.get_idea(user_id, num)
    if not idea:
        return None, "Идея с таким номером не найдена. Посмотрите /list"
    storage.publish_idea(idea[0])
    storage.save_metrics(idea[0], views, likes, comments)
    return {"title": idea[1], "views": views, "likes": likes, "comments": comments}, None


def skill_report(chat_id):
    """Навык 6 (часть 2): еженедельный отчёт и рекомендация. Вход: метрики из БД."""
    user_id = storage.ensure_user(chat_id)
    rows = storage.weekly_report(user_id)
    if not rows:
        return None
    best = max(rows, key=lambda r: r[2])
    total_views = sum(r[2] for r in rows)
    total_likes = sum(r[3] for r in rows)
    rec = f"Рекомендация: делайте больше роликов в формате «{best[1][:35]}…» — он дал лучший охват."
    return {"rows": rows, "total_views": total_views, "total_likes": total_likes,
            "best": best[1], "rec": rec}
