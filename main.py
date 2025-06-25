import telebot
from better_profanity import profanity
import os

# Список всех файлов с нецензурной лексикой
bad_word_files = ['my_bad_words.txt', 'file1.txt', 'file2.txt']

# 🔧 Создание файлов, если они не существуют
for filename in bad_word_files:
    if not os.path.exists(filename):
        with open(filename, 'w', encoding='utf-8') as f:
            f.write('вырадак\n' if filename == 'my_bad_words.txt' else 'примерслово\n')

# 📥 Загрузка слов из всех файлов
def load_words_from_file(filename):
    with open(filename, encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip()]

all_bad_words = []
for file in bad_word_files:
    all_bad_words.extend(load_words_from_file(file))

# Убираем дубликаты
all_bad_words = list(set(all_bad_words))

# 🧠 Загружаем слова в фильтр
profanity.load_censor_words(all_bad_words)

# 🚀 Инициализация бота
bot = telebot.TeleBot('7909192888:AAHGTSaOa2h-VRum_bdTTK6mDtS9hXAi2us')  # Замените на свой токен

# 👋 Команда приветствия
@bot.message_handler(commands=['start'])
def start_command(message):
    bot.reply_to(message, 'Привет! Я бот-администратор, который фильтрует нецензурную брань.')

# 🧹 Удаление сообщений с матом
@bot.message_handler(func=lambda message: True)
def message_handler(message):
    if profanity.contains_profanity(message.text):
        try:
            bot.delete_message(message.chat.id, message.message_id)
            bot.send_message(message.chat.id, f'{message.from_user.first_name}, нецензурные слова удаляются автоматически.')
        except Exception as e:
            bot.reply_to(message, 'Пожалуйста, избегайте нецензурной лексики (не удалось удалить сообщение).')

# ▶️ Запуск бота
if __name__ == "__main__":
    try:
        bot.polling(non_stop=True)
    except Exception as e:
        print(f"Ошибка произошла: {e}")