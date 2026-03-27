"""
Планировщик постов для Terra Danza
Генерация и публикация в Telegram через GigaChat API
"""

import requests
import random
import time
import json
import os
from datetime import datetime, timedelta
from config import GIGACHAT_AUTH_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID, PROJECT_INFO

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class GigaChatAPI:
    """Работа с GigaChat API для генерации контента"""
    
    def __init__(self, auth_key: str):
        self.auth_key = auth_key
        self.access_token = None
        self.token_expires_at = 0
        self.base_url = "https://gigachat.devices.sberbank.ru/api/v1"
        self.auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    
    def get_access_token(self) -> str:
        """Получение OAuth токена (действует 30 минут)"""
        import uuid
        headers = {
            "Authorization": f"Basic {self.auth_key}",
            "RqUID": str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = {"scope": "GIGACHAT_API_PERS"}
        
        try:
            response = requests.post(self.auth_url, headers=headers, data=data, verify=False, timeout=30)
            response.raise_for_status()
            result = response.json()
            self.access_token = result.get("access_token")
            self.token_expires_at = time.time() + 1800
            print("[GigaChat] Access token получен")
            return self.access_token
        except Exception as e:
            print(f"[Ошибка] Не удалось получить токен: {e}")
            return None
    
    def chat(self, message: str, system_prompt: str = None) -> str:
        """Отправка запроса к GigaChat и получение ответа"""
        if not self.access_token or time.time() >= self.token_expires_at:
            self.get_access_token()
        
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": message})
        
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json={"model": "GigaChat", "messages": messages},
                verify=False,
                timeout=60
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except Exception as e:
            print(f"[Ошибка] GigaChat: {e}")
            return None


class TelegramAPI:
    """Работа с Telegram Bot API для публикации постов"""
    
    def __init__(self, token: str):
        self.base_url = f"https://api.telegram.org/bot{token}"
    
    def send_message(self, chat_id, text: str) -> bool:
        """Отправка текстового сообщения в канал"""
        try:
            response = requests.post(
                f"{self.base_url}/sendMessage",
                json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
                timeout=30
            )
            response.raise_for_status()
            if response.json().get("ok"):
                print("[Telegram] Пост опубликован!")
                return True
            return False
        except Exception as e:
            print(f"[Ошибка] Telegram: {e}")
            return False
    
    def send_photo(self, chat_id, photo_url: str, caption: str = None) -> bool:
        """Отправка фото с подписью в канал"""
        payload = {"chat_id": chat_id, "photo": photo_url, "parse_mode": "HTML"}
        if caption:
            payload["caption"] = caption
        
        try:
            response = requests.post(f"{self.base_url}/sendPhoto", json=payload, timeout=30)
            response.raise_for_status()
            if response.json().get("ok"):
                print("[Telegram] Фото опубликовано!")
                return True
            return False
        except Exception as e:
            print(f"[Ошибка] Telegram: {e}")
            return False


# Список реальных танцев для генерации постов
REAL_DANCES = [
    "танец живота", "хака (маори)", "ирландский степ", "венский вальс", 
    "ча-ча-ча", "румба", "пасодобль", "джайв", "сальса", "бачата", 
    "меренге", "капоэйра", "катхак", "бхаратанатьям", "одисси", "сиртаки",
    "лезгинка", "гопак", "хоровод", "фанданго", "свинг",
    "рок-н-ролл", "линди-хоп", "чарльстон", "фокстрот", "квикстеп",
    "контемпорари", "брейк-данс", "балет", "полонез", "мамба"
]


def generate_post(giga: GigaChatAPI, dance: str, hashtag: str) -> str:
    """Генерация поста о конкретном танце через GigaChat"""
    system_prompt = f"""Ты — SMM-копирайтер для Telegram-канала Terra Danza об истории мирового танца.

СТИЛЬ: короткие абзацы по 1-2 предложения, конкретные факты с датами, минимум эмодзи (📍, 💃, 🌍, 👘).

ЗАПРЕЩЕНО: придумывать несуществующие танцы, общие фразы ("танцы Востока"), много эмодзи.

ФОРМАТ ПОСТА:
{dance} | Краткий подзаголовок
{hashtag}

Исторический контекст (когда, где появился).
Культурный контекст (народ, традиции).

Особенности:
— особенность 1
— особенность 2
— особенность 3

Интересный факт или современное значение.
Вовлекающий вопрос читателю? 💃

РЕАЛЬНЫЕ ТАНЦЫ: {', '.join(REAL_DANCES)}

Отвечай только текстом поста."""
    
    return giga.chat(f"Напиши пост о танце '{dance}' с хештегом {hashtag}.", system_prompt)


def save_posts(posts: list):
    """Сохранение запланированных постов в JSON-файл"""
    with open("scheduled_posts.json", "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)
    print("[OK] Посты сохранены")


def load_posts() -> list:
    """Загрузка запланированных постов из JSON-файла"""
    if os.path.exists("scheduled_posts.json"):
        with open("scheduled_posts.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def main():
    """Главная функция: меню выбора режима работы"""
    if GIGACHAT_AUTH_KEY == "ВАШ_AUTHORIZATION_KEY":
        print("[Ошибка] Заполните GIGACHAT_AUTH_KEY в config.py")
        return
    
    print("=" * 50)
    print(f"Terra Danza - Планировщик постов")
    print(f"Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    print("=" * 50)
    
    print("\n1. Генерировать новые посты")
    print("2. Опубликовать запланированные")
    print("3. Показать запланированные")
    
    mode = input("\nРежим (1/2/3): ").strip()
    hashtags = PROJECT_INFO['hashtags']
    
    if mode == "1":
        # Генерация новых постов
        count = input("Сколько постов? (по умолчанию 3): ").strip()
        count = int(count) if count.isdigit() else 3
        
        interval = input("Интервал в минутах? (по умолчанию 5): ").strip()
        interval = int(interval) if interval.isdigit() else 5
        
        giga = GigaChatAPI(GIGACHAT_AUTH_KEY)
        selected_dances = random.sample(REAL_DANCES, min(count, len(REAL_DANCES)))
        posts = []
        
        for i, dance in enumerate(selected_dances):
            hashtag = hashtags[i % len(hashtags)]  # Чередование хештегов
            print(f"\n[{i+1}/{count}] Генерация: {dance} [{hashtag}]")
            
            post_text = generate_post(giga, dance, hashtag)
            
            if post_text:
                print(f"\n--- Пост {i+1} ---")
                print(post_text)
                print("----------------------------")
                
                url = input("URL изображения (Enter - без): ").strip()
                image_url = url.split()[0] if url else None
                
                posts.append({
                    "text": post_text,
                    "topic": dance,
                    "hashtag": hashtag,
                    "imageUrl": image_url,
                    "scheduled_time": (datetime.now() + timedelta(minutes=i * interval)).strftime("%d.%m.%Y %H:%M"),
                    "published": False
                })
        
        save_posts(posts)
        
        print("\nПосты запланированы!")
        for i, p in enumerate(posts):
            print(f"{i+1}. {p['topic']} [{p['hashtag']}] - {p['scheduled_time']}")
        
        if input("\nОпубликовать сейчас? (y/n): ").lower() == 'y':
            telegram = TelegramAPI(TELEGRAM_BOT_TOKEN)
            for i, post in enumerate(posts):
                if i > 0:
                    print(f"\nОжидание {interval} минут...")
                    time.sleep(interval * 60)
                
                print(f"\n[{i+1}/{len(posts)}] Публикация: {post['topic']}")
                
                if post['imageUrl']:
                    telegram.send_photo(TELEGRAM_CHANNEL_ID, post['imageUrl'], post['text'])
                else:
                    telegram.send_message(TELEGRAM_CHANNEL_ID, post['text'])
                
                post['published'] = True
            
            save_posts(posts)
            print("\n[OK] Все посты опубликованы!")
    
    elif mode == "2":
        # Публикация ранее запланированных постов
        posts = load_posts()
        if not posts:
            print("[Ошибка] Нет запланированных постов")
            return
        
        telegram = TelegramAPI(TELEGRAM_BOT_TOKEN)
        
        for i, post in enumerate(posts):
            if post.get('published'):
                print(f"[{i+1}] Пропущен: {post['topic']}")
                continue
            
            print(f"\n[{i+1}/{len(posts)}] Публикация: {post['topic']}")
            
            if post.get('imageUrl'):
                telegram.send_photo(TELEGRAM_CHANNEL_ID, post['imageUrl'], post['text'])
            else:
                telegram.send_message(TELEGRAM_CHANNEL_ID, post['text'])
            
            post['published'] = True
            if i < len(posts) - 1:
                time.sleep(5 * 60)  # 5 минут между постами
        
        save_posts(posts)
        print("\n[OK] Публикация завершена!")
    
    elif mode == "3":
        # Просмотр статуса запланированных постов
        posts = load_posts()
        if not posts:
            print("[Инфо] Нет запланированных постов")
            return
        
        print(f"\nЗапланировано: {len(posts)}")
        for i, post in enumerate(posts):
            status = "✅ Опубликован" if post.get('published') else "⏳ Ожидает"
            print(f"\n[{i+1}] {post['topic']} [{post['hashtag']}] - {status}")


if __name__ == "__main__":
    main()
