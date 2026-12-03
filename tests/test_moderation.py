import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from main import WordFilter, Moderator


def message(text=None, caption=None, chat_type="supergroup", chat_id=-100):
    return SimpleNamespace(chat=SimpleNamespace(type=chat_type, id=chat_id),
                           message_id=1, text=text, caption=caption)


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.filter = WordFilter(["дурак", "чёрт", "плохая фраза", "примерслово"])

    def test_case_punctuation(self):
        self.assertTrue(self.filter.contains("ДУРАК!"))
        self.assertTrue(self.filter.contains("черт"))
        self.assertTrue(self.filter.contains("плохая, фраза"))

    def test_obfuscation(self):
        self.assertTrue(self.filter.contains("дур\u200bак"))
        self.assertTrue(self.filter.contains("дурaк"))

    def test_no_substring_or_placeholder(self):
        for text in ("дураковка", "примерслово", "привет", None, ""):
            self.assertFalse(self.filter.contains(text))

    def test_real_dictionaries(self):
        self.assertTrue(WordFilter.from_files().contains("дурак"))


class ModerationTests(unittest.TestCase):
    def setUp(self):
        self.bot = Mock()
        self.moderator = Moderator(self.bot, WordFilter(["дурак"]), clock=lambda: 10)

    def test_text_caption_and_notice_limit(self):
        self.moderator.handle(message(text="дурак"))
        self.moderator.handle(message(caption="дурак"))
        self.assertEqual(self.bot.delete_message.call_count, 2)
        self.assertEqual(self.bot.send_message.call_count, 1)

    def test_ignore_private_and_clean_messages(self):
        self.moderator.handle(message(text="дурак", chat_type="private"))
        self.moderator.handle(message(text="привет"))
        self.moderator.handle(message())
        self.bot.delete_message.assert_not_called()

    def test_allowed_chats(self):
        self.moderator.allowed_chats = {-200}
        self.moderator.handle(message(text="дурак"))
        self.bot.delete_message.assert_not_called()

    def test_delete_error(self):
        self.bot.delete_message.side_effect = RuntimeError("test")
        self.moderator.handle(message(text="дурак"))
        self.bot.send_message.assert_called_once()
        self.assertIn("не удалось", self.bot.send_message.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
