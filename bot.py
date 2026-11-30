
import os
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (ApplicationBuilder, CommandHandler, ContextTypes,
                          MessageHandler, filters)



import storage
import skills as sk

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise SystemExit("Не найден BOT_TOKEN. Скопируйте .env.example в .env и впишите токен от @BotFather.")

WELCOME = (
    "👋 Привет! Я TokBuddy — ИИ-агент для TikTok-блогера.\n\n"
    "Команды:\n"
    "/idea <ниша> — предложить 5 идей для видео\n"
    "/script <№> — написать сценарий\n"
    "/plan <№> <время> — запланировать публикацию (например: /plan 1 19:00)\n"
    "/desc <№> — описание и хештеги\n"
    "/done <№> <просмотры> <лайки> <комменты> — видео опубликовано, внести метрики\n"
    "/list — список идей\n"
    "/report — еженедельный отчёт с рекомендацией"
)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def cmd_idea(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = " ".join(context.args) if context.args else "домашние десерты"
    await update.message.reply_text(f"🔎 Анализирую тренды ниши «{niche}», генерирую идеи...")
    ideas = sk.skill_ideas(update.effective_chat.id, niche)
    lines = "\n".join(f"{i+1}. {t}" for i, t in enumerate(ideas))
    await update.message.reply_text(
        f"✅ 5 идей для ниши «{niche}»:\n\n{lines}\n\n"
        "Выберите номер: /script <№> — напишу сценарий."
    )


async def cmd_script(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Формат: /script <№ идеи>")
        return
    result, err = sk.skill_script(update.effective_chat.id, int(context.args[0]))
    if err:
        await update.message.reply_text(err)
        return
    await update.message.reply_text(
        f"🎬 Сценарий для «{result['title']}» (ID {result['idea_id']}):\n\n"
        f"Хук: {result['hook']}\n\n{result['script']}"
    )
    await update.message.reply_text("Хотите поправить сценарий? Правки за вами. Далее: /plan <№> <время>")


async def cmd_plan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Формат: /plan <№> <время HH:MM>")
        return
    result, err = sk.skill_plan(update.effective_chat.id, int(context.args[0]), context.args[1])
    if err:
        await update.message.reply_text(err)
        return
    await update.message.reply_text(
        f"🗓 «{result['title']}» запланировано на {result['time']}. "
        "Публикация остаётся за вами — снимайте! После выхода видео: /done <№> <просмотры> <лайки> <комменты>"
    )


async def cmd_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Формат: /desc <№ идеи>")
        return
    result, err = sk.skill_desc(update.effective_chat.id, int(context.args[0]))
    if err:
        await update.message.reply_text(err)
        return
    await update.message.reply_text(f"📝 Описание и хештеги:\n\n{result['desc']}")


async def cmd_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 4:
        await update.message.reply_text("Формат: /done <№> <просмотры> <лайки> <комменты>")
        return
    result, err = sk.skill_done(update.effective_chat.id,
                                int(context.args[0]),
                                int(context.args[1]),
                                int(context.args[2]),
                                int(context.args[3]))
    if err:
        await update.message.reply_text(err)
        return
    await update.message.reply_text(
        f"📊 Записал: «{result['title']}» — {result['views']} просмотров, "
        f"{result['likes']} лайков, {result['comments']} комментариев.\n"
        "Метрики сохранены в память агента."
    )


async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = storage.ensure_user(update.effective_chat.id)
    rows = storage.list_ideas(user_id)
    if not rows:
        await update.message.reply_text("Пока нет идей. Начните с /idea <ниша>")
        return
    icon = {"proposed": "🆕", "approved": "✅", "published": "📈"}
    lines = "\n".join(f"{i+1}. {icon.get(st, '')} {t}" for i, (id_, t, st) in enumerate(rows))
    await update.message.reply_text("📋 Ваши идеи:\n\n" + lines)


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rep = sk.skill_report(update.effective_chat.id)
    if not rep:
        await update.message.reply_text("Данных пока нет. Сначала: /idea, потом /done после публикации.")
        return
    lines = "\n".join(f"• {t[:40]} — {v} просм., {l} лайк., {c} комм." for _, t, v, l, c in rep["rows"])
    await update.message.reply_text(
        f"📊 Отчёт за неделю\n\n{lines}\n\n"
        f"Всего: {rep['total_views']} просмотров, {rep['total_likes']} лайков.\n\n"
        f"🤖 {rep['rec']}"
    )


async def fallback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Не понял запрос 🤔 Используйте команды:\n" + WELCOME.split("Команды:")[1])


def main():
    storage.init_db()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("idea", cmd_idea))
    app.add_handler(CommandHandler("script", cmd_script))
    app.add_handler(CommandHandler("plan", cmd_plan))
    app.add_handler(CommandHandler("desc", cmd_desc))
    app.add_handler(CommandHandler("done", cmd_done))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, fallback))
    print("TokBuddy запущен. Нажмите Ctrl+C для остановки.")
    app.run_polling()


if __name__ == "__main__":
    main()
