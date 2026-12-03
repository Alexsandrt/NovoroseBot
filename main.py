"""Telegram group moderation using the existing local dictionaries."""
import logging
import os
from pathlib import Path
import re
import time
import unicodedata

LOG = logging.getLogger("moderation")
BASE = Path(__file__).resolve().parent
WORD_FILES = ("my_bad_words.txt", "file1.txt", "file2.txt")
CONTENT_TYPES = ["text", "photo", "video", "animation", "document", "audio", "voice"]
GROUP_TYPES = {"group", "supergroup"}
LOOKALIKES = str.maketrans("aceopxykmthb", "асеорхукмтнв")


def tokens(text):
    text = unicodedata.normalize("NFKC", text or "").casefold().replace("ё", "е")
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    result = []
    for word in re.findall(r"[^\W_]+", text):
        if re.search(r"[а-я]", word) and re.search(r"[a-z]", word):
            word = word.translate(LOOKALIKES)
        result.append(word)
    return tuple(result)


class WordFilter:
    def __init__(self, words):
        self.by_length = {}
        for word in words:
            phrase = tokens(word.strip())
            if phrase and word.strip().casefold() != "примерслово":
                self.by_length.setdefault(len(phrase), set()).add(phrase)

    @classmethod
    def from_files(cls, directory=BASE):
        words = []
        for name in WORD_FILES:
            # Missing files should not silently disable moderation.
            words.extend((directory / name).read_text(encoding="utf-8-sig").splitlines())
        result = cls(words)
        if not result.by_length:
            raise ValueError("Empty moderation dictionary")
        return result

    def contains(self, text):
        parts = tokens(text)
        return any(
            parts[i:i+n] in phrases
            for n, phrases in self.by_length.items()
            for i in range(len(parts) - n + 1)
        )


class Moderator:
    def __init__(self, bot, word_filter, allowed_chats=None, clock=time.monotonic):
        self.bot = bot
        self.word_filter = word_filter
        self.allowed_chats = allowed_chats
        self.clock = clock
        self.last_warning = {}

    def handle(self, message):
        chat = message.chat
        if chat.type not in GROUP_TYPES:
            return
        if self.allowed_chats is not None and chat.id not in self.allowed_chats:
            return
        if not self.word_filter.contains(message.text or message.caption or ""):
            return

        try:
            self.bot.delete_message(chat.id, message.message_id)
        except Exception as exc:
            # Do not log request URLs, tokens or private message text.
            LOG.warning("Deletion failed in chat %s (%s)", chat.id, type(exc).__name__)
            warning = "Пожалуйста, соблюдайте правила общения. Боту не удалось удалить сообщение."
        else:
            warning = "Сообщение удалено: пожалуйста, соблюдайте правила общения."

        now = self.clock()
        # One notice per chat per 15 seconds; still delete every matching message.
        self.last_warning = {
            key: value for key, value in self.last_warning.items() if now - value < 15
        }
        if chat.id in self.last_warning:
            return
        self.last_warning[chat.id] = now
        try:
            self.bot.send_message(chat.id, warning)
        except Exception as exc:
            LOG.warning("Notice failed in chat %s (%s)", chat.id, type(exc).__name__)


def run():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN before starting the bot.")
    raw_chats = os.environ.get("TELEGRAM_CHAT_IDS", "").strip()
    try:
        allowed_chats = {int(x.strip()) for x in raw_chats.split(",")} if raw_chats else None
        word_filter = WordFilter.from_files()
    except (OSError, UnicodeError, ValueError):
        raise SystemExit("Check dictionary files and TELEGRAM_CHAT_IDS.")

    import telebot

    # Process sequentially so moderation and notice rate limiting remain consistent.
    telebot.logger.disabled = True
    bot = telebot.TeleBot(token, threaded=False, parse_mode=None)
    moderator = Moderator(bot, word_filter, allowed_chats)

    @bot.message_handler(commands=["start", "help"])
    def help_command(message):
        if message.chat.type == "private":
            try:
                bot.reply_to(message, "Я бот-модератор. Добавьте меня в группу администратором с правом удаления сообщений.")
            except Exception as exc:
                LOG.warning("Help response failed (%s)", type(exc).__name__)
        else:
            moderator.handle(message)

    bot.register_message_handler(moderator.handle, func=lambda message: True,
                                 content_types=CONTENT_TYPES)
    bot.register_edited_message_handler(moderator.handle, func=lambda message: True,
                                        content_types=CONTENT_TYPES)
    LOG.info("Moderation started")
    bot.infinity_polling(timeout=20, long_polling_timeout=20,
                         skip_pending=True, allowed_updates=["message", "edited_message"],
                         logger_level=logging.CRITICAL)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run()
