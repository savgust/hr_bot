import asyncio
import logging
import os
import json
from datetime import datetime
from typing import List, Dict, Optional
import aiohttp
import gspread
from google.oauth2.service_account import Credentials
from dotenv import load_dotenv

import google.generativeai as genai

load_dotenv()

logger = logging.getLogger(__name__)


# ==================== GEMINI AI INTEGRATION ====================

async def generate_questions_gemini(direction: str, direction_name: str, count: int = 10) -> List[Dict]:
    """
    Генерация вопросов через Google Gemini AI (новое API)
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("❌ GEMINI_API_KEY не найден в .env!")
        return []

    genai.configure(api_key=api_key)

    topics_map = {
        "data_science": ["Pandas", "Machine Learning", "Statistics", "Data Visualization", "Neural Networks"],
        "backend": ["REST API", "Databases", "Authentication", "Caching", "Microservices"],
        "frontend": ["React", "JavaScript", "CSS", "State Management", "Performance"],
        "devops": ["Docker", "Kubernetes", "CI/CD", "Monitoring", "Infrastructure"],
        "product": ["Product Strategy", "User Research", "Metrics", "Roadmap", "Agile"],
        "analytics": ["SQL", "Data Analysis", "A/B Testing", "Metrics", "Reporting"],
        "ux_ui": ["User Experience", "Prototyping", "Design Systems", "Usability", "Accessibility"]
    }

    topics = topics_map.get(direction, ["General"])

    prompt = f"""Ты профессиональный HR-специалист IT-компании. Создай {count} тестовых вопросов для оценки кандидата на позицию {direction_name}.

ТРЕБОВАНИЯ:
1. Вопросы профессиональные, 4 варианта ответа, один правильный
2. Темы: {', '.join(topics)}
3. Ответ строго в JSON без markdown:
[
  {{
    "question": "...",
    "options": ["...", "...", "...", "..."],
    "correct": 0,
    "topic": "..."
  }}
]
"""

    try:
        # ✅ новая модель (работает)
        model = genai.GenerativeModel("gemini-2.0-flash")
        response = await asyncio.to_thread(model.generate_content, prompt)

        text = response.text.strip()

        # убираем обёртку, если модель вернула с ```json
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        questions = json.loads(text)

        valid_questions = []
        for q in questions:
            if all(k in q for k in ["question", "options", "correct", "topic"]):
                if isinstance(q["options"], list) and len(q["options"]) == 4:
                    valid_questions.append(q)

        logger.info(f"✅ Сгенерировано {len(valid_questions)} валидных вопросов")
        return valid_questions[:count]

    except json.JSONDecodeError as e:
        logger.error(f"❌ Ошибка парсинга JSON: {e}")
        logger.error(f"Ответ: {text[:400]}")
        return []

    except Exception as e:
        logger.error(f"❌ Ошибка при работе с Gemini: {e}")
        return []

# ==================== GOOGLE SHEETS INTEGRATION ====================

async def send_to_google_sheets(candidate_data: Dict) -> bool:
    """
    Отправка результатов теста в Google Sheets

    Args:
        candidate_data: словарь с данными кандидата

    Returns:
        True если успешно, False если ошибка
    """
    try:
        sheet_id = os.getenv("GOOGLE_SHEET_ID")
        credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "google_credentials.json")

        if not sheet_id:
            logger.warning("⚠️ GOOGLE_SHEET_ID не указан")
            return False

        if not os.path.exists(credentials_file):
            logger.error(f"❌ Файл {credentials_file} не найден")
            return False

        # Подключение к Google Sheets (синхронно, но быстро)
        def sync_write():
            scopes = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]

            creds = Credentials.from_service_account_file(credentials_file, scopes=scopes)
            client = gspread.authorize(creds)

            # Открываем таблицу
            sheet = client.open_by_key(sheet_id)
            worksheet = sheet.sheet1  # Первый лист

            # Проверяем заголовки
            headers = worksheet.row_values(1)
            if not headers:
                # Создаём заголовки
                worksheet.append_row([
                    "Дата",
                    "Имя",
                    "Username",
                    "Telegram ID",
                    "Направление",
                    "Правильных ответов",
                    "Всего вопросов",
                    "Процент",
                    "Статус"
                ])

            # Добавляем данные
            row = [
                datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
                candidate_data.get("full_name", "Unknown"),
                f"@{candidate_data.get('username', 'unknown')}",
                str(candidate_data.get("telegram_id", "")),
                candidate_data.get("direction_name", "Unknown"),
                str(candidate_data.get("correct_answers", 0)),
                str(candidate_data.get("total_questions", 0)),
                f"{candidate_data.get('percentage', 0):.1f}%",
                candidate_data.get("status", "Unknown")
            ]

            worksheet.append_row(row)
            logger.info("✅ Данные записаны в Google Sheets")
            return True

        # Запускаем синхронную функцию в executor
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, sync_write)
        return result

    except Exception as e:
        logger.error(f"❌ Ошибка записи в Google Sheets: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


# ==================== ТЕСТИРОВАНИЕ ====================

async def test_integrations():
    """Тестирование интеграций"""
    print("🧪 Тестирование интеграций...\n")

    # Тест Gemini
    print("1️⃣ Тест Gemini AI:")
    questions = await generate_questions_gemini("data_science", "Data Science", count=3)
    if questions:
        print(f"✅ Gemini работает! Сгенерировано {len(questions)} вопросов")
        print(f"   Пример: {questions[0]['question'][:50]}...")
    else:
        print("❌ Gemini не работает")

    print("\n2️⃣ Тест Google Sheets:")
    test_data = {
        "telegram_id": 123456789,
        "username": "test_user",
        "full_name": "Test User",
        "direction": "data_science",
        "direction_name": "Data Science",
        "correct_answers": 7,
        "total_questions": 10,
        "percentage": 70.0,
        "status": "Passed",
        "completed_at": datetime.now().isoformat()
    }

    result = await send_to_google_sheets(test_data)
    if result:
        print("✅ Google Sheets работает!")
    else:
        print("❌ Google Sheets не работает")

    print("\n✅ Тестирование завершено!")


if __name__ == "__main__":
    asyncio.run(test_integrations())