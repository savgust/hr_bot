import asyncio
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv

# Импорты для работы с БД и интеграциями
from database import SessionLocal, Candidate, TestSession, init_db
from integrations import send_to_google_sheets, generate_questions_gemini

load_dotenv()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
HR_CHAT_ID = os.getenv("HR_CHAT_ID")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в .env файле!")
if not HR_CHAT_ID:
    raise ValueError("HR_CHAT_ID не найден в .env файле!")

# Логирование
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Состояния FSM
class TestStates(StatesGroup):
    choosing_direction = State()
    testing = State()


# Направления
DIRECTIONS = {
    "data_science": "📊 Data Science",
    "backend": "⚙️ Backend (Python/Java)",
    "frontend": "🎨 Frontend (React/Vue)",
    "devops": "☁️ DevOps / Cloud",
    "product": "📋 Product / Project Management",
    "analytics": "📈 Data Analytics",
    "ux_ui": "🎯 UX/UI Design"
}

# Стандартные вопросы (fallback если Gemini не работает)
DEFAULT_TESTS = {
    "data_science": [
        {"question": "Что делает функция groupby() в pandas?",
         "options": ["Сортирует данные", "Объединяет данные по категориям", "Удаляет дубликаты",
                     "Создаёт сводную таблицу"],
         "correct": 1, "topic": "Pandas"},
        {"question": "Какой алгоритм используется для классификации?",
         "options": ["K-Means", "Random Forest", "PCA", "DBSCAN"],
         "correct": 1, "topic": "Machine Learning"},
        {"question": "Что такое overfitting?",
         "options": ["Недообучение модели", "Переобучение модели", "Оптимизация гиперпараметров",
                     "Балансировка классов"],
         "correct": 1, "topic": "Machine Learning"},
        {"question": "Какая метрика используется для оценки регрессионных моделей?",
         "options": ["Accuracy", "F1-score", "RMSE", "AUC-ROC"],
         "correct": 2, "topic": "Metrics"},
        {"question": "Что делает функция train_test_split()?",
         "options": ["Обучает модель", "Делит данные на обучающую и тестовую выборки", "Тестирует модель",
                     "Валидирует результаты"],
         "correct": 1, "topic": "Data Preparation"},
        {"question": "Какой алгоритм НЕ является методом кластеризации?",
         "options": ["K-Means", "DBSCAN", "Логистическая регрессия", "Hierarchical clustering"],
         "correct": 2, "topic": "Machine Learning"},
        {"question": "Что такое feature engineering?",
         "options": ["Отбор признаков", "Создание и преобразование признаков", "Удаление выбросов",
                     "Нормализация данных"],
         "correct": 1, "topic": "Feature Engineering"},
        {"question": "Какая библиотека используется для визуализации данных в Python?",
         "options": ["NumPy", "Pandas", "Matplotlib", "Scikit-learn"],
         "correct": 2, "topic": "Visualization"},
        {"question": "Что такое cross-validation?",
         "options": ["Метод оптимизации", "Техника валидации модели", "Способ очистки данных", "Алгоритм обучения"],
         "correct": 1, "topic": "Model Validation"},
        {"question": "Какой алгоритм подходит для работы с временными рядами?",
         "options": ["Decision Tree", "ARIMA", "K-Means", "SVM"],
         "correct": 1, "topic": "Time Series"}
    ],
    "backend": [
        {"question": "Что такое REST API?",
         "options": ["База данных", "Архитектурный стиль для веб-сервисов", "Фреймворк", "Язык программирования"],
         "correct": 1, "topic": "API"},
        {"question": "Какой HTTP метод используется для создания ресурса?", "options": ["GET", "POST", "PUT", "DELETE"],
         "correct": 1, "topic": "HTTP"},
        {"question": "Что такое ORM?",
         "options": ["Object-Relational Mapping", "Online Resource Manager", "Operational Risk Management",
                     "Output Response Model"], "correct": 0, "topic": "Database"},
        {"question": "Что означает ACID в базах данных?",
         "options": ["Принципы транзакций", "Тип базы данных", "Язык запросов", "Метод индексации"], "correct": 0,
         "topic": "Database"},
        {"question": "Какой код статуса означает успешный запрос?", "options": ["404", "500", "200", "302"],
         "correct": 2, "topic": "HTTP"},
        {"question": "Что такое middleware?",
         "options": ["База данных", "Промежуточное ПО для обработки запросов", "Фронтенд фреймворк", "Тип сервера"],
         "correct": 1, "topic": "Architecture"},
        {"question": "Для чего используется Redis?",
         "options": ["Кэширование данных", "Компиляция кода", "Тестирование", "Дизайн UI"], "correct": 0,
         "topic": "Caching"},
        {"question": "Что такое JWT?",
         "options": ["JavaScript Testing", "JSON Web Token", "Java Web Tools", "Just Web Type"], "correct": 1,
         "topic": "Authentication"},
        {"question": "Какой принцип SOLID отвечает за единственную ответственность?",
         "options": ["Open/Closed", "Single Responsibility", "Liskov Substitution", "Dependency Inversion"],
         "correct": 1, "topic": "Design Patterns"},
        {"question": "Что такое микросервисная архитектура?",
         "options": ["Один большой сервис", "Множество независимых сервисов", "Тип базы данных", "Фронтенд паттерн"],
         "correct": 1, "topic": "Architecture"}
    ],
    "frontend": [
        {"question": "Что такое Virtual DOM в React?",
         "options": ["Реальная DOM структура", "Легковесная копия DOM в памяти", "База данных", "CSS фреймворк"],
         "correct": 1, "topic": "React"},
        {"question": "Какой хук используется для управления состоянием в React?",
         "options": ["useEffect", "useState", "useContext", "useRef"], "correct": 1, "topic": "React Hooks"},
        {"question": "Что такое props в React?",
         "options": ["Глобальное состояние", "Параметры компонента", "CSS стили", "API запросы"], "correct": 1,
         "topic": "React"},
        {"question": "Что делает async/await в JavaScript?",
         "options": ["Создаёт циклы", "Упрощает работу с промисами", "Объявляет переменные", "Импортирует модули"],
         "correct": 1, "topic": "JavaScript"},
        {"question": "Что такое CSS Flexbox?",
         "options": ["Библиотека JavaScript", "Модель макета для выравнивания элементов", "Фреймворк", "Препроцессор"],
         "correct": 1, "topic": "CSS"},
        {"question": "Что такое замыкание (closure) в JavaScript?",
         "options": ["Функция с доступом к внешним переменным", "Цикл", "Условный оператор", "Тип данных"],
         "correct": 0, "topic": "JavaScript"},
        {"question": "Для чего используется useEffect?",
         "options": ["Управление состоянием", "Побочные эффекты", "Роутинг", "Стилизация"], "correct": 1,
         "topic": "React Hooks"},
        {"question": "Что такое CSS Grid?",
         "options": ["Система сеток для макетов", "JavaScript библиотека", "Тип базы данных", "Фреймворк"],
         "correct": 0, "topic": "CSS"},
        {"question": "Что такое event delegation?",
         "options": ["Удаление событий", "Делегирование обработки событий родительскому элементу", "Создание событий",
                     "Блокировка событий"], "correct": 1, "topic": "JavaScript"},
        {"question": "Что такое Web Components?",
         "options": ["React компоненты", "Нативные пользовательские элементы", "CSS классы", "Node.js модули"],
         "correct": 1, "topic": "Web Standards"}
    ],
    "devops": [
        {"question": "Что такое CI/CD?",
         "options": ["Система мониторинга", "Continuous Integration/Continuous Deployment", "Облачная платформа",
                     "База данных"], "correct": 1, "topic": "CI/CD"},
        {"question": "Для чего используется Docker?",
         "options": ["Контейнеризация приложений", "Управление базами данных", "Тестирование кода",
                     "Версионный контроль"], "correct": 0, "topic": "Docker"},
        {"question": "Что такое Kubernetes?",
         "options": ["Язык программирования", "Оркестрация контейнеров", "CI/CD инструмент", "Облачный провайдер"],
         "correct": 1, "topic": "Kubernetes"},
        {"question": "Что такое Infrastructure as Code (IaC)?",
         "options": ["Управление инфраструктурой через код", "Язык программирования", "Тип базы данных",
                     "Протокол передачи данных"], "correct": 0, "topic": "IaC"},
        {"question": "Для чего используется Terraform?",
         "options": ["Мониторинг", "Управление инфраструктурой", "Тестирование", "Логирование"], "correct": 1,
         "topic": "Terraform"},
        {"question": "Что такое Blue-Green Deployment?",
         "options": ["Цветовая схема", "Стратегия развертывания с двумя окружениями", "Тип тестирования",
                     "База данных"], "correct": 1, "topic": "Deployment"},
        {"question": "Для чего используется Prometheus?",
         "options": ["Контейнеризация", "Мониторинг и алертинг", "Развертывание", "Версионирование"], "correct": 1,
         "topic": "Monitoring"},
        {"question": "Что такое GitOps?",
         "options": ["Git команды", "Управление инфраструктурой через Git", "Тип репозитория", "Язык программирования"],
         "correct": 1, "topic": "GitOps"},
        {"question": "Что такое Service Mesh?",
         "options": ["Сеть для управления микросервисами", "Тип базы данных", "Frontend фреймворк",
                     "Облачный провайдер"], "correct": 0, "topic": "Microservices"},
        {"question": "Для чего используется Ansible?",
         "options": ["Контейнеризация", "Автоматизация конфигурации", "Мониторинг", "Тестирование"], "correct": 1,
         "topic": "Automation"}
    ],
    "product": [
        {"question": "Что такое MVP?",
         "options": ["Minimum Viable Product", "Maximum Value Proposition", "Market Validation Process",
                     "Multi-Version Platform"], "correct": 0, "topic": "Product Management"},
        {"question": "Что такое User Story?",
         "options": ["Биография пользователя", "Описание функциональности с точки зрения пользователя",
                     "История компании", "Дизайн интерфейса"], "correct": 1, "topic": "Agile"},
        {"question": "Что означает KPI?",
         "options": ["Key Performance Indicator", "Knowledge Process Integration", "Keyword Position Index",
                     "Keep Product Innovative"], "correct": 0, "topic": "Metrics"},
        {"question": "Что такое Agile?",
         "options": ["Язык программирования", "Гибкая методология разработки", "Инструмент тестирования",
                     "База данных"], "correct": 1, "topic": "Agile"},
        {"question": "Что такое Product Backlog?",
         "options": ["Архив старых проектов", "Приоритизированный список задач продукта", "История изменений",
                     "Список багов"], "correct": 1, "topic": "Scrum"},
        {"question": "Что такое Product-Market Fit?",
         "options": ["Соответствие продукта рынку", "Маркетинговая стратегия", "Тип исследования", "Метод продаж"],
         "correct": 0, "topic": "Product Strategy"},
        {"question": "Что такое Sprint в Scrum?",
         "options": ["Быстрый бег", "Фиксированный период разработки", "Тип встречи", "Документ"], "correct": 1,
         "topic": "Scrum"},
        {"question": "Что такое OKR?",
         "options": ["Objectives and Key Results", "Online Knowledge Repository", "Operational Key Requirements",
                     "Overall Kit Roadmap"], "correct": 0, "topic": "Goal Setting"},
        {"question": "Что такое Customer Journey Map?",
         "options": ["Карта офиса", "Визуализация пути клиента", "География клиентов", "План маркетинга"], "correct": 1,
         "topic": "UX Research"},
        {"question": "Что такое Feature Flag?",
         "options": ["Флаг страны", "Механизм включения/выключения функций", "Тип дизайна", "Метод тестирования"],
         "correct": 1, "topic": "Development"}
    ],
    "analytics": [
        {"question": "Что такое SQL?",
         "options": ["Язык запросов к базам данных", "Фреймворк Python", "Инструмент визуализации", "Тип базы данных"],
         "correct": 0, "topic": "SQL"},
        {"question": "Что делает команда GROUP BY в SQL?",
         "options": ["Сортирует данные", "Группирует строки по значениям", "Удаляет дубликаты", "Создаёт индекс"],
         "correct": 1, "topic": "SQL"},
        {"question": "Что такое метрика конверсии?",
         "options": ["Скорость загрузки сайта", "Процент пользователей, совершивших целевое действие",
                     "Количество посетителей", "Время на сайте"], "correct": 1, "topic": "Metrics"},
        {"question": "Что такое A/B тестирование?",
         "options": ["Метод сравнения двух версий продукта", "Тестирование производительности", "Проверка безопасности",
                     "Стресс-тестирование"], "correct": 0, "topic": "Testing"},
        {"question": "Какой инструмент используется для визуализации данных?",
         "options": ["SQL", "Tableau", "Git", "Docker"], "correct": 1, "topic": "Visualization"},
        {"question": "Что такое ETL?",
         "options": ["Extract, Transform, Load", "End To Line", "Execute Test Load", "Evaluate Total Loss"],
         "correct": 0, "topic": "Data Engineering"},
        {"question": "Что такое когортный анализ?",
         "options": ["Анализ конкурентов", "Анализ групп пользователей по времени", "Финансовый анализ",
                     "Анализ рисков"], "correct": 1, "topic": "Analytics Methods"},
        {"question": "Что такое Funnel Analysis?",
         "options": ["Анализ воронки продаж", "Анализ финансов", "Анализ кода", "Анализ дизайна"], "correct": 0,
         "topic": "Conversion Analysis"},
        {"question": "Что такое Data Warehouse?",
         "options": ["Склад товаров", "Хранилище данных для аналитики", "Тип базы данных", "Облачное хранилище"],
         "correct": 1, "topic": "Data Storage"},
        {"question": "Что такое Retention Rate?",
         "options": ["Скорость загрузки", "Процент удержания пользователей", "Количество новых пользователей",
                     "Время на сайте"], "correct": 1, "topic": "Metrics"}
    ],
    "ux_ui": [
        {"question": "Что такое UX?",
         "options": ["Внешний вид интерфейса", "Пользовательский опыт взаимодействия с продуктом", "Тип шрифта",
                     "Цветовая схема"], "correct": 1, "topic": "UX"},
        {"question": "Что такое wireframe?",
         "options": ["Финальный дизайн", "Схематичный макет интерфейса", "Код сайта", "Анимация"], "correct": 1,
         "topic": "Design"},
        {"question": "Что означает принцип KISS в дизайне?",
         "options": ["Keep It Simple, Stupid", "Key Interface System Structure", "Kinetic Interactive Style Sheet",
                     "Knowledge Integration Support System"], "correct": 0, "topic": "Design Principles"},
        {"question": "Что такое прототип?",
         "options": ["Готовый продукт", "Ранняя версия продукта для тестирования концепции", "Документация",
                     "Финальный код"], "correct": 1, "topic": "Prototyping"},
        {"question": "Какой инструмент используется для создания дизайна интерфейсов?",
         "options": ["Git", "Figma", "Docker", "PostgreSQL"], "correct": 1, "topic": "Tools"},
        {"question": "Что такое Design System?",
         "options": ["Операционная система", "Набор правил и компонентов дизайна", "Тип сайта", "База данных"],
         "correct": 1, "topic": "Design Systems"},
        {"question": "Что такое Information Architecture?",
         "options": ["Архитектура зданий", "Структурирование информации в продукте", "Тип дизайна", "Программирование"],
         "correct": 1, "topic": "IA"},
        {"question": "Что такое Usability Testing?",
         "options": ["Тестирование кода", "Тестирование удобства использования", "Нагрузочное тестирование",
                     "Безопасность"], "correct": 1, "topic": "Testing"},
        {"question": "Что такое Heuristic Evaluation?",
         "options": ["Финансовая оценка", "Экспертная оценка удобства интерфейса", "Тестирование производительности",
                     "Анализ кода"], "correct": 1, "topic": "UX Methods"},
        {"question": "Что такое Accessibility (a11y)?",
         "options": ["Доступность продукта для всех пользователей", "Скорость загрузки", "Дизайн", "Безопасность"],
         "correct": 0, "topic": "Accessibility"}
    ]
}

# Хранилище активных тестов
user_sessions = {}

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


async def set_bot_commands():
    """Установка команд бота"""
    commands = [
        types.BotCommand(command="start", description="🚀 Начать тестирование"),
        types.BotCommand(command="test", description="📝 Пройти тест"),
        #types.BotCommand(command="results", description="📊 Мои результаты"),
        types.BotCommand(command="help", description="❓ Справка"),
    ]
    await bot.set_my_commands(commands)


@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Начало работы"""
    user_id = message.from_user.id
    username = message.from_user.username or "unknown"
    full_name = message.from_user.full_name or "Unknown User"

    # Сохраняем/обновляем кандидата
    db = SessionLocal()
    try:
        candidate = db.query(Candidate).filter(Candidate.telegram_id == user_id).first()
        if not candidate:
            candidate = Candidate(
                telegram_id=user_id,
                username=username,
                full_name=full_name,
                directions_history={},
                best_results={},
                total_tests_completed=0,
                average_score=0.0
            )
            db.add(candidate)
            logger.info(f"✅ Создан новый кандидат: {full_name} (ID: {user_id})")
        else:
            candidate.username = username
            candidate.full_name = full_name
            candidate.updated_at = datetime.now()
            logger.info(f"🔄 Обновлён кандидат: {full_name} (ID: {user_id})")
        db.commit()
    except Exception as e:
        logger.error(f"❌ Ошибка БД: {e}")
        db.rollback()
    finally:
        db.close()

    keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text=name, callback_data=f"dir_{key}")]
        for key, name in DIRECTIONS.items()
    ])

    await message.answer(
        f"👋 Привет, {full_name}!\n\n"
        f"Я HR-бот для первичного тестирования кандидатов.\n\n"
        f"📋 Доступные команды:\n"
        f"/start - Начать тестирование\n"
        f"/test - Пройти тест\n"
        #f"/results - Мои результаты\n"
        f"/help - Справка\n\n"
        f"Выберите направление:",
        reply_markup=keyboard
    )
    await state.set_state(TestStates.choosing_direction)


@dp.message(Command("test"))
async def cmd_test(message: types.Message, state: FSMContext):
    """Запуск теста"""
    await cmd_start(message, state)


# @dp.message(Command("results"))
# async def cmd_results(message: types.Message):
#     """Просмотр результатов"""
#     user_id = message.from_user.id
#     db = SessionLocal()
#
#     try:
#         candidate = db.query(Candidate).filter(Candidate.telegram_id == user_id).first()
#
#         if not candidate:
#             await message.answer("📊 У вас пока нет профиля.\n\nИспользуйте /start для начала.")
#             return
#
#         sessions = db.query(TestSession).filter(
#             TestSession.telegram_id == user_id
#         ).order_by(TestSession.completed_at.desc()).limit(10).all()
#
#         if not sessions:
#             await message.answer("📊 У вас пока нет завершённых тестов.\n\nИспользуйте /start для начала.")
#             return
#
#         results_text = f"📊 <b>Результаты для {candidate.full_name}</b>\n\n"
#         results_text += f"🎯 <b>Общая статистика:</b>\n"
#         results_text += f"   • Всего тестов: {candidate.total_tests_completed}\n"
#         results_text += f"   • Средний балл: {candidate.average_score:.1f}%\n\n"
#         results_text += "📝 <b>История тестирований:</b>\n\n"
#
#         for i, session in enumerate(sessions, 1):
#             status_emoji = "✅" if session.status == "Passed" else "⚠️" if session.status == "Review" else "❌"
#             results_text += (
#                 f"{i}. {status_emoji} <b>{session.direction_name}</b>\n"
#                 f"   Результат: {session.correct_answers}/{session.total_questions} ({session.percentage:.0f}%)\n"
#                 f"   Статус: {session.status}\n"
#                 f"   Дата: {session.completed_at.strftime('%d.%m.%Y %H:%M')}\n\n"
#             )
#
#         if candidate.best_results:
#             results_text += "\n🏆 <b>Лучшие результаты:</b>\n"
#             for direction, result in candidate.best_results.items():
#                 dir_name = DIRECTIONS.get(direction, direction)
#                 results_text += f"   • {dir_name}: {result['percentage']:.0f}%\n"
#
#         await message.answer(results_text, parse_mode="HTML")
#
#     except Exception as e:
#         logger.error(f"❌ Ошибка: {e}")
#         await message.answer("❌ Ошибка получения результатов.")
#     finally:
#         db.close()


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Справка"""
    help_text = (
        "📖 <b>Справка по HR-боту</b>\n\n"
        "<b>Команды:</b>\n"
        "/start - Начать тестирование\n"
        "/test - Пройти тест\n"
        #"/results - Мои результаты\n"
        "/help - Эта справка\n\n"
        "<b>Как работает:</b>\n"
        "1️⃣ Выберите направление\n"
        "2️⃣ Ответьте на 10 вопросов\n"
        "3️⃣ Получите результат\n"
        "4️⃣ HR получит отчёт\n\n"
        "<b>Оценка:</b>\n"
        "✅ 70-100% - Интервью\n"
        "⚠️ 50-69% - Доп. оценка\n"
        "❌ 0-49% - Подготовка\n"
    )
    await message.answer(help_text, parse_mode="HTML")


@dp.callback_query(F.data.startswith("dir_"))
async def choose_direction(callback: types.CallbackQuery, state: FSMContext):
    """Выбор направления и генерация вопросов"""
    direction = callback.data.replace("dir_", "")
    user_id = callback.from_user.id

    # Генерируем вопросы через Gemini
    use_gemini = os.getenv("USE_GEMINI_GENERATION", "false").lower() == "true"
    questions = []
    generated = False

    if use_gemini:
        try:
            await callback.message.edit_text(
                "🤖 <b>Генерирую вопросы...</b>\n"
                "⏳ Подождите 5-10 секунд...",
                parse_mode="HTML"
            )

            questions = await generate_questions_gemini(direction, DIRECTIONS[direction], count=10)

            if questions and len(questions) >= 5:
                generated = True
                logger.info(f"✅ Сгенерировано {len(questions)} вопросов для {direction}")
            else:
                logger.warning(f"⚠️ Недостаточно вопросов от Gemini, используем стандартные")
                questions = DEFAULT_TESTS.get(direction, [])
        except Exception as e:
            logger.error(f"❌ Ошибка Gemini: {e}")
            questions = DEFAULT_TESTS.get(direction, [])
    else:
        questions = DEFAULT_TESTS.get(direction, [])

    if not questions or len(questions) < 5:
        await callback.message.edit_text("❌ Недостаточно вопросов. Попробуйте другое направление.")
        return

    # Сохраняем сессию
    user_sessions[user_id] = {
        "username": callback.from_user.username or "unknown",
        "full_name": callback.from_user.full_name or "Unknown",
        "direction": direction,
        "direction_name": DIRECTIONS[direction],
        "questions": questions,
        "answers": [],
        "current_question": 0,
        "started_at": datetime.now().isoformat(),
        "generated_by": "gemini" if generated else "manual"
    }

    await callback.message.edit_text(
        f"✅ Направление: <b>{DIRECTIONS[direction]}</b>\n\n"
        f"📝 Вопросов: {len(questions)}\n"
        f"{'🤖 Вопросы от AI' if generated else '📚 Стандартные вопросы'}\n\n"
        f"⏱ Отвечайте внимательно!\n\n"
        f"Нажмите кнопку для начала:",
        reply_markup=types.InlineKeyboardMarkup(inline_keyboard=[
            [types.InlineKeyboardButton(text="🚀 Начать тест", callback_data="start_test")]
        ]),
        parse_mode="HTML"
    )
    await state.set_state(TestStates.testing)


@dp.callback_query(F.data == "start_test")
async def start_test(callback: types.CallbackQuery):
    """Начало теста"""
    await send_question(callback.message, callback.from_user.id)


async def send_question(message: types.Message, user_id: int):
    """Отправка вопроса"""
    session = user_sessions.get(user_id)
    if not session:
        await message.answer("❌ Сессия истекла. Используйте /start")
        return

    question_num = session["current_question"]
    questions = session["questions"]

    if question_num >= len(questions):
        await finish_test(message, user_id)
        return

    question = questions[question_num]

    # Клавиатура с вариантами
    keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(
            text=f"{chr(97 + i)}) {option}",
            callback_data=f"ans_{question_num}_{i}"
        )]
        for i, option in enumerate(question["options"])
    ])

    text = (
        f"❓ <b>Вопрос {question_num + 1}/{len(questions)}</b>\n\n"
        f"{question['question']}"
    )

    try:
        await message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except Exception:
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@dp.callback_query(F.data.startswith("ans_"))
async def process_answer(callback: types.CallbackQuery):
    """Обработка ответа"""
    user_id = callback.from_user.id
    data = callback.data.replace("ans_", "").split("_")
    question_num = int(data[0])
    answer = int(data[1])

    session = user_sessions.get(user_id)
    if not session:
        await callback.message.answer("❌ Сессия истекла. Используйте /start")
        return

    questions = session["questions"]
    correct = questions[question_num]["correct"]
    topic = questions[question_num].get("topic", "General")

    # Сохраняем ответ
    session["answers"].append({
        "question_num": question_num,
        "question": questions[question_num]["question"],
        "answer": answer,
        "correct": correct,
        "is_correct": answer == correct,
        "topic": topic
    })

    # Следующий вопрос
    session["current_question"] += 1

    # Подтверждение ответа
    await callback.answer("✅ Ответ принят")

    # Отправляем следующий вопрос
    await send_question(callback.message, user_id)


async def finish_test(message: types.Message, user_id: int):
    """Завершение теста"""
    session = user_sessions.get(user_id)
    if not session:
        await message.answer("❌ Сессия истекла.")
        return

    answers = session["answers"]
    direction = session["direction"]

    # Подсчёт результатов
    correct_count = sum(1 for ans in answers if ans["is_correct"])
    total_count = len(answers)
    percentage = (correct_count / total_count) * 100

    # Статус
    if percentage >= 70:
        recommendation = "✅ Рекомендуется техническое интервью"
        status = "Passed"
    elif percentage >= 50:
        recommendation = "⚠️ Рекомендуется дополнительная оценка"
        status = "Review"
    else:
        recommendation = "❌ Требуется дополнительная подготовка"
        status = "Failed"

    # Анализ тем
    topics_correct = {}
    topics_total = {}
    for ans in answers:
        topic = ans["topic"]
        topics_total[topic] = topics_total.get(topic, 0) + 1
        if ans["is_correct"]:
            topics_correct[topic] = topics_correct.get(topic, 0) + 1

    strong_topics = [t for t in topics_total if topics_correct.get(t, 0) / topics_total[t] >= 0.7]
    weak_topics = [t for t in topics_total if topics_correct.get(t, 0) / topics_total[t] < 0.5]

    # Сохранение в БД
    db = SessionLocal()
    try:
        candidate = db.query(Candidate).filter(Candidate.telegram_id == user_id).first()

        if candidate:
            # Обновляем статистику
            candidate.total_tests_completed += 1
            candidate.last_test_at = datetime.now()

            # История направлений
            if not candidate.directions_history:
                candidate.directions_history = {}
            candidate.directions_history[direction] = candidate.directions_history.get(direction, 0) + 1

            # Лучшие результаты
            if not candidate.best_results:
                candidate.best_results = {}

            if direction not in candidate.best_results or percentage > candidate.best_results[direction].get(
                    "percentage", 0):
                candidate.best_results[direction] = {
                    "percentage": percentage,
                    "status": status,
                    "date": datetime.now().isoformat(),
                    "correct": correct_count,
                    "total": total_count
                }

            # Средний балл
            all_sessions = db.query(TestSession).filter(TestSession.telegram_id == user_id).all()
            total_percentage = sum(s.percentage for s in all_sessions) + percentage
            candidate.average_score = total_percentage / (len(all_sessions) + 1)

            candidate.updated_at = datetime.now()

            # Создаём запись теста
            test_session = TestSession(
                telegram_id=user_id,
                candidate_id=candidate.id,
                username=session["username"],
                full_name=session["full_name"],
                direction=direction,
                direction_name=session["direction_name"],
                total_questions=total_count,
                correct_answers=correct_count,
                percentage=percentage,
                status=status,
                answers=answers,
                strong_topics=strong_topics,
                weak_topics=weak_topics,
                started_at=datetime.fromisoformat(session["started_at"]),
                completed_at=datetime.now(),
                hr_notified=False,
                sheets_sent=False
            )

            db.add(test_session)
            db.commit()
            db.refresh(test_session)

            logger.info(
                f"✅ Тест сохранён для {session['full_name']}: {correct_count}/{total_count} ({percentage:.1f}%)")

    except Exception as e:
        logger.error(f"❌ Ошибка БД: {e}")
        import traceback
        logger.error(traceback.format_exc())
        db.rollback()
    finally:
        db.close()

    # Отправка результатов кандидату
    await message.edit_text(
        f"🎉 <b>Тест завершён!</b>\n\n"
        f"📊 <b>Ваш результат:</b> {correct_count}/{total_count} ({percentage:.0f}%)\n\n"
        f"{recommendation}\n\n"
        f"✅ <b>Сильные стороны:</b> {', '.join(strong_topics) if strong_topics else 'Нет данных'}\n"
        f"⚠️ <b>Зоны роста:</b> {', '.join(weak_topics) if weak_topics else 'Отлично!'}\n\n"
        f"📨 Результаты отправлены HR-специалисту.\n"
        f"📞 Мы свяжемся с вами в ближайшее время.",
        parse_mode="HTML"
    )

    # Отправка в HR
    await send_hr_report(user_id, session, correct_count, total_count, percentage, status, recommendation,
                         strong_topics, weak_topics)

    # Отправка в интеграции
    await send_to_integrations(user_id, session, correct_count, total_count, percentage, status)

    # Очищаем сессию
    if user_id in user_sessions:
        del user_sessions[user_id]


async def send_hr_report(user_id, session, correct_count, total_count, percentage, status, recommendation,
                         strong_topics, weak_topics):
    """Отправка отчёта HR"""
    report = (
        "📋 <b>НОВЫЙ РЕЗУЛЬТАТ ТЕСТИРОВАНИЯ</b>\n\n"
        f"👤 <b>Кандидат:</b> {session['full_name']}\n"
        f"📱 <b>Username:</b> @{session['username']}\n"
        f"🎯 <b>Направление:</b> {session['direction_name']}\n\n"
        f"📊 <b>Результат:</b> {correct_count}/{total_count} ({percentage:.0f}%)\n"
        f"📈 <b>Статус:</b> {status}\n\n"
        f"💡 <b>Рекомендация:</b>\n{recommendation}\n\n"
    )

    if strong_topics:
        report += f"✅ <b>Сильные стороны:</b> {', '.join(strong_topics)}\n\n"

    if weak_topics:
        report += f"⚠️ <b>Зоны роста:</b> {', '.join(weak_topics)}\n\n"

    report += (
        f"📅 <b>Дата:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
        f"🔗 <b>Контакт:</b> @{session['username']}\n"
        f"🆔 <b>ID:</b> {user_id}"
    )

    try:
        await bot.send_message(HR_CHAT_ID, report, parse_mode="HTML")
        logger.info(f"✅ Отчёт отправлен HR для {session['full_name']}")

        # Обновляем статус
        db = SessionLocal()
        try:
            test_session = db.query(TestSession).filter(
                TestSession.telegram_id == user_id
            ).order_by(TestSession.completed_at.desc()).first()

            if test_session:
                test_session.hr_notified = True
                test_session.hr_notified_at = datetime.now()
                db.commit()
        except Exception as e:
            logger.error(f"❌ Ошибка обновления статуса: {e}")
            db.rollback()
        finally:
            db.close()

    except Exception as e:
        logger.error(f"❌ Ошибка отправки HR: {e}")


async def send_to_integrations(user_id, session, correct_count, total_count, percentage, status):
    """Отправка в Google Sheets"""
    candidate_data = {
        "telegram_id": user_id,
        "username": session["username"],
        "full_name": session["full_name"],
        "direction": session["direction"],
        "direction_name": session["direction_name"],
        "correct_answers": correct_count,
        "total_questions": total_count,
        "percentage": percentage,
        "status": status,
        "completed_at": datetime.now().isoformat()
    }

    sheet_id = os.getenv("GOOGLE_SHEET_ID")

    if not sheet_id:
        logger.info("⚠️ Google Sheets не настроен")
        return

    try:
        result = await send_to_google_sheets(candidate_data)

        if result:
            logger.info(f"✅ Данные отправлены в Google Sheets для {session['full_name']}")

            # Обновляем статус
            db = SessionLocal()
            try:
                test_session = db.query(TestSession).filter(
                    TestSession.telegram_id == user_id
                ).order_by(TestSession.completed_at.desc()).first()

                if test_session:
                    test_session.sheets_sent = True
                    test_session.sheets_sent_at = datetime.now()
                    db.commit()
            except Exception as e:
                logger.error(f"❌ Ошибка обновления статуса: {e}")
                db.rollback()
            finally:
                db.close()
        else:
            logger.error(f"❌ Не удалось отправить в Google Sheets")

    except Exception as e:
        logger.error(f"❌ Ошибка Google Sheets: {e}")


async def main():
    """Запуск бота"""
    try:
        init_db()
        logger.info("✅ База данных инициализирована")
    except Exception as e:
        logger.error(f"❌ Ошибка БД: {e}")

    try:
        await set_bot_commands()
        logger.info("✅ Команды установлены")
    except Exception as e:
        logger.error(f"❌ Ошибка команд: {e}")

    logger.info("🤖 Бот запущен!")
    logger.info(f"📱 HR Chat ID: {HR_CHAT_ID}")

    if os.getenv("GEMINI_API_KEY") and os.getenv("USE_GEMINI_GENERATION") == "true":
        logger.info("🤖 Gemini AI: ВКЛЮЧЕН")
    else:
        logger.info("📝 Стандартные вопросы")

    if os.getenv("GOOGLE_SHEET_ID"):
        logger.info("📊 Google Sheets: ВКЛЮЧЕН")
    else:
        logger.info("📊 Google Sheets: ВЫКЛЮЧЕН")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())