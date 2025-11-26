from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, JSON, Float, Text, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Конфигурация БД
DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Candidate(Base):
    """
    Модель кандидата - хранит профиль пользователя и ВСЮ историю тестирований
    """
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True, nullable=False)
    username = Column(String, nullable=True)
    full_name = Column(String, nullable=False)

    # История всех направлений которые проходил кандидат
    # Формат: {"data_science": 2, "backend": 1}
    directions_history = Column(JSON, default={})

    # Лучший результат по каждому направлению
    # Формат: {"data_science": {"percentage": 80, "status": "Passed", "date": "2024-11-13"}}
    best_results = Column(JSON, default={})

    # Временные метки
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_test_at = Column(DateTime, nullable=True)


class TestSession(Base):
    """
    Модель сессии тестирования - каждая попытка сохраняется отдельной записью.
    Теперь добавлено поле results — для хранения всего результата в виде JSON.
    """
    __tablename__ = "test_sessions"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, nullable=False, index=True)
    telegram_id = Column(Integer, nullable=False, index=True)

    # Информация о кандидате
    username = Column(String, nullable=True)
    # full_name убрано, берём через связь с Candidate при необходимости

    # Направление тестирования
    direction = Column(String, nullable=False, index=True)
    direction_name = Column(String, nullable=False)

    # Старые поля для отчётности (оставляем)
    total_questions = Column(Integer, nullable=False)
    correct_answers = Column(Integer, nullable=False)
    percentage = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # Passed, Review, Failed

    # Детали ответов
    answers = Column(JSON, nullable=False)

    # Анализ тем
    strong_topics = Column(JSON, nullable=True)
    weak_topics = Column(JSON, nullable=True)

    # Новое универсальное поле JSON с полной структурой результата
    results = Column(JSON, nullable=True)

    # Временные метки
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Отправка в HR и Google Sheets
    hr_notified = Column(Boolean, default=False)
    hr_notified_at = Column(DateTime, nullable=True)
    sheets_sent = Column(Boolean, default=False)
    sheets_sent_at = Column(DateTime, nullable=True)

    # Прочие заметки
    notes = Column(Text, nullable=True)


class Question(Base):
    """
    Модель вопроса - для хранения сгенерированных вопросов
    """
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    direction = Column(String, nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    options = Column(JSON, nullable=False)  # Массив из 4 вариантов
    correct_answer = Column(Integer, nullable=False)  # Индекс правильного ответа (0-3)
    topic = Column(String, nullable=True)
    difficulty = Column(String, nullable=True)  # easy, medium, hard

    # Генерация
    generated_by = Column(String, nullable=True)  # gemini, manual
    generated_at = Column(DateTime, default=datetime.utcnow)

    # Статус использования
    is_active = Column(Boolean, default=True)
    times_used = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """
    Инициализация базы данных - создание всех таблиц
    """
    try:
        Base.metadata.create_all(bind=engine)
        print("✅ База данных успешно инициализирована!")
        print("📊 Созданы таблицы:")
        print("   - candidates (профили кандидатов)")
        print("   - test_sessions (история всех тестов)")
        print("   - questions (банк вопросов)")
    except Exception as e:
        print(f"❌ Ошибка инициализации БД: {e}")
        raise


def get_db():
    """
    Получить сессию БД для работы с данными
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    print("🔧 Инициализация базы данных...")
    init_db()
    print("✅ Готово!")
