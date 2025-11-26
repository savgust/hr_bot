HR Skills Test Bot (Telegram Bot)

Telegram-бот для первичного тестирования кандидатов по профессиональным навыкам.
Проект реализован как MVP для автоматизации первичного скрининга и сокращения нагрузки на HR-команду.

🚀 Основные возможности
Для кандидата:
Выбор направления:
    Data Science
    Backend (Python/Java)
    Frontend (React/Vue)
    DevOps / Cloud
    Product / Project Management
    Data Analytics
    UX/UI Design

Генерация тестов (5–10 вопросов).
Ответы через inline-кнопки.
Получение детального результата и рекомендаций.

Для HR:
Автоматическое уведомление в Telegram-чат:
ФИО
username
направление
баллы
процент
статус
сильные/слабые темы
время теста
Автоматическая запись результатов в Google Sheets.

Интеграции:
Google Gemini 2.0 Flash — генерация тестовых вопросов.
Google Sheets — запись результатов.
PostgreSQL — хранение профилей и истории тестов.

🧩 Технологический стек
Python 3.11
Aiogram 3.4
SQLAlchemy 2.0
PostgreSQL
Docker / Docker Compose
Google Gemini API
Google Sheets API (gspread)


⚙️ Установка и запуск
1. Клонировать проект
````
git clone <repo_url>
cd hr-bot
````
2. Создать .env
````
BOT_TOKEN=your_bot_token_here
HR_CHAT_ID=-1001234567890
DB_PASSWORD=yourpassword
DATABASE_URL=postgresql+psycopg2://postgres:yourpassword@localhost:5432/hr_bot
USE_GEMINI_GENERATION=true
GEMINI_API_KEY=your_gemini_key
GOOGLE_SHEET_ID=your_sheet_id
GOOGLE_CREDENTIALS_FILE=google_credentials.json
````
3. Установить зависимости (локально)
````
pip install -r requirements.txt
````
4. Запуск через Docker
````
docker-compose up --build
````

Будут запущены:
PostgreSQL
контейнер Telegram-бота

🧠 Логика работы
1. Пользователь вводит /start
регистрируется в базе
выбирает направление

2. Генерация вопросов
если активирован Gemini → генерация 10 вопросов
если нет → используется fallback-набор

3. Прохождение теста
10 вопросов, варианты a/b/c/d
результаты сохраняются

4. Итог
подсчёт:
количество правильных
процент
статус (Passed / Review / Failed)
сильные и слабые темы
кандидат получает отчёт
HR получает подробный отчёт в Telegram
результаты автоматически пишутся в Google Sheets
всё сохраняется в PostgreSQL

🗄 Модели базы данных
candidates
telegram_id
full_name
username
directions_history
best_results
last_test_at
timestamps
test_sessions
направление
вопросы
ответы
процент
статус
сильные/слабые темы

отметки:
hr_notified
sheets_sent
questions
вопрос
варианты
правильный ответ
тема
сложность
источник генерации (Gemini/manual)
🤖 Gemini интеграция

Используется модель:
gemini-2.0-flash

Особенности:
генерация 5–10 вопросов
строго в формате JSON
автоматическая очистка ответа
fallback при ошибках
📊 Google Sheets интеграция

Для записи результатов используется:
gspread
сервис-аккаунт (google_credentials.json)

Каждая запись содержит:
дату
имя
username
telegram id
направление
правильных
всего
процент
статус

🐳 Docker
Dockerfile:
Python 3.11 slim
установка зависимостей

запуск:
инициализация БД
запуск бота

docker-compose:
контейнер PostgreSQL (volume)
контейнер бота (зависит от БД)

🧪 Тестирование интеграций
````
python integrations.py
````

Проверяет:
генерацию Gemini
запись Google Sheets