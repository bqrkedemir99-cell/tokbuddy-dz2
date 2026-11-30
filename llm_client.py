# -*- coding: utf-8 -*-
"""llm_client.py — слой языковой модели.

По умолчанию работает MockLLM — полностью офлайн, без API-ключей.
При наличии бесплатного ключа GigaChat в .env автоматически
используется GigaChatLLM. Остальной код системы не меняется.
"""
import os

USE_GIGACHAT = bool(os.getenv("GIGACHAT_CREDENTIALS"))


class MockLLM:
    """Офлайн-генератор: детерминированные шаблоны под нишу и тему."""

    def generate_ideas(self, niche, count=5):
        base = [
            "3 ингредиента, 5 минут: {n} без выпечки",
            "Ошибки в приготовлении {n}, которые совершают все",
            "Секретный лайфхак для идеальных {n}",
            "Что будет, если добавить в {n} одну странную добавку",
            "Рецепт {n}, который спасает вечер за 60 секунд",
        ]
        return [b.format(n=niche or "домашние десерты") for b in base[:count]]

    def generate_hook(self, topic):
        return "Подожди, это правда работает?! " + str(topic)[:40]

    def generate_script(self, topic):
        return (
            "1. 0-2 сек (хук): крупный кадр результата + вопрос зрителю.\n"
            "2. 3-10 сек: проблема — почему обычно не получается.\n"
            "3. 11-30 сек: пошаговое действие, 3 шага, каждый с крупным планом.\n"
            "4. Финал: результат + призыв: «Сохрани, чтобы не потерять!»"
        )

    def generate_description(self, topic, niche):
        tags = ["#" + (niche or "рецепты").replace(" ", ""), "#foodtok", "#лайфхак", "#рецептдня"]
        return f"{topic} — простой рецепт шаг за шагом 🍰\n" + " ".join(tags)


class GigaChatLLM(MockLLM):
    """Заготовка для реальной LLM. Требует ключ GigaChat в .env.
    Для MVP методы наследуются от MockLLM — интерфейс тот же,
    поэтому остальная система не замечает подмены."""

    def __init__(self):
        self.credentials = os.getenv("GIGACHAT_CREDENTIALS")
        # Здесь можно инициализировать SDK GigaChat
        # и заменить методы на реальные вызовы модели.


def get_llm():
    return GigaChatLLM() if USE_GIGACHAT else MockLLM()
