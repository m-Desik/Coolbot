import sqlite3
import time
import random
import requests

print("=== APEX BOT ===", flush=True)

# =====================================
# НАСТРОЙКИ
# =====================================

TOKEN = "9294875776:AAEiSo3I8x1pu5KGpnNtU8wQ_XKuFYcxpEk"
ADMIN_ID = 1466471916
GROUP_ID = -1001234567890                  # ID закрытой группы
SECOND_BOT_USERNAME = "ApexPresentaion01bot"   # Юзернейм второго бота БЕЗ @

TOKEN = TOKEN.strip()
API = f"https://telegram.org{TOKEN}/"

# =====================================
# БАЗА ДАННЫХ
# =====================================

db = sqlite3.connect("apex.db")
db.row_factory = sqlite3.Row

db.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT,
    user_id INTEGER,
    username TEXT,
    tariff TEXT,
    subject TEXT,
    topic TEXT,
    deadline TEXT,
    details TEXT,
    status TEXT DEFAULT 'Новая'
)
""")

columns = [row["name"] for row in db.execute("PRAGMA table_info(orders)").fetchall()]
if "order_number" not in columns:
    db.execute("ALTER TABLE orders ADD COLUMN order_number TEXT")

db.execute("""
CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_order_number
ON orders(order_number)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS support_chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    status TEXT DEFAULT 'Открыт'
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS support_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER,
    sender TEXT,
    message TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

db.commit()

# =====================================
# ТАРИФЫ И СОСТОЯНИЯ
# =====================================

TARIFFS = [
    "ECONOMY — 150 ₽",
    "OPTIMA — 350 ₽",
    "PREMIUM — 800 ₽",
    "APEX PROJECT — 3000–5000 ₽"
]

users = {}
support_mode = set()

# =====================================
# TELEGRAM API
# =====================================

def api(method, data=None):
    response = requests.post(API + method, json=data or {}, timeout=(15, 45))
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(result)
    return result["result"]


def send(chat_id, text, keyboard=None):
    data = {"chat_id": chat_id, "text": text}
    if keyboard:
        data["reply_markup"] = {"keyboard": keyboard, "resize_keyboard": True}
    api("sendMessage", data)


def username_of(user):
    return user.get("username") or "без_username"


# =====================================
# ГЛАВНОЕ МЕНЮ И УСЛУГИ
# =====================================

def menu(chat_id):
    keyboard = [
        ["Оформить заказ"],
        ["Наши услуги", "Мои заказы"],
        ["💬 Поддержка"]
    ]
    send(
        chat_id,
        "APEX — презентации на высшем уровне.\n\nВыбери нужный раздел:",
        keyboard
    )


def show_services(chat_id):
    text = (
        "УСЛУГИ APEX\n\n"
        "ECONOMY — 150 ₽\n"
        "ИИ-генерация, минимальные ручные правки.\n\n"
        "OPTIMA — 350 ₽\n"
        "Контент подбирается и пишется вручную, Gamma используется для дизайна.\n\n"
        "PREMIUM — 800 ₽\n"
        "Ручная работа, индивидуальный дизайн, переходы и детали.\n\n"
        "APEX PROJECT — 3000–5000 ₽\n"
        "Комплексная работа: презентация, документ проекта, анкета и информационная брошюра.\n\n"
        "Указанные цены действуют при заказе за неделю и более до сдачи.\n"
        "Условия срочности уточняются при оформлении."
    )
    send(chat_id, text)


def generate_order_number():
    while True:
        number = f"APEX-{random.randint(100000, 999999)}"
        exists = db.execute("SELECT id FROM orders WHERE order_number = ?", (number,)).fetchone()
        if not exists:
            return number


# =====================================
# ОФОРМЛЕНИЕ ЗАКАЗА
# =====================================

def start_order(chat_id):
    users[chat_id] = {"step": "tariff", "data": {}}
    keyboard = [[tariff] for tariff in TARIFFS]
    keyboard.append(["Отмена"])
    send(chat_id, "ОФОРМЛЕНИЕ ЗАКАЗА\n\nВыбери подходящий тариф:", keyboard)


def ask_next(chat_id):
    user = users.get(chat_id)
    if not user:
        return
    step = user["step"]
    if step == "subject":
        send(chat_id, "1/4. По какому предмету нужна работа?", [["Отмена"]])
    elif step == "topic":
        send(chat_id, "2/4. Напиши тему презентации или проекта.", [["Отмена"]])
    elif step == "deadline":
        send(chat_id, "3/4. Когда нужно сдать работу?\nНапример: 15 января.", [["Отмена"]])
    elif step == "details":
        send(
            chat_id,
            "4/4. Дополнительные пожелания:\n"
            "Количество слайдов, требования учителя, стиль оформления и другие детали.\n\n"
            "Если пожеланий нет, напиши: Нет.",
            [["Отмена"]]
        )


def save_order(chat_id, user):
    data = user["data"]
    uname = user.get("username") or "без_username"

    while True:
        number = generate_order_number()
        try:
            db.execute("""
                INSERT INTO orders (
                    order_number, user_id, username, tariff, subject, topic, deadline, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                number, chat_id, uname,
                data["tariff"], data["subject"], data["topic"], data["deadline"], data["details"]
            ))
            db.commit()
            break
        except sqlite3.IntegrityError:
            continue

    users.pop(chat_id, None)

    support_link = f"https://t.me{SECOND_BOT_USERNAME}?start={number}"

    send(
        chat_id,
        "СПАСИБО ЗА ЗАКАЗ!\n\n"
        "Твоя заявка успешно оформлена.\n\n"
        f"Номер заказа: {number}\n"
        f"Тариф: {data['tariff']}\n"
        f"Предмет: {data['subject']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n\n"
        f"Для общения с менеджером перейди во второго бота:\n{support_link}"
    )

    group_card = (
        f"🆕 ЗАЯВКА {number}\n"
        f"Клиент: @{uname} [ID:{chat_id}]\n"
        f"Тариф: {data['tariff']}\n"
        f"Предмет: {data['subject']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n"
        f"Пожелания: {data['details']}\n"
        f"Статус: Новая"
    )

    try:
        send(GROUP_ID, group_card)
    except Exception as e:
        print("Ошибка отправки в группу:", e, flush=True)

    send(
        ADMIN_ID,
        f"{group_card}\n\n"
        f"Принять: /accept {number}\n"
        f"Отклонить: /reject {number}"
    )

    menu(chat_id)


# =====================================
# МОИ ЗАКАЗЫ
# =====================================

def my_orders(chat_id):
    rows = db.execute("""
        SELECT order_number, tariff, topic, status
        FROM orders
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 20
    """, (chat_id,)).fetchall()

    if not rows:
        send(chat_id, "У тебя пока нет заказов.")
        return

    text = "ТВОИ ЗАКАЗЫ\n\n"
    for order in rows:
        text += (
            f"Номер: {order['order_number']}\n"
            f"Тариф: {order['tariff']}\n"
            f"Тема: {order['topic']}\n"
            f"Статус: {order['status']}\n\n"
        )
    send(chat_id, text)


# =====================================
# ПОДДЕРЖКА
# =====================================

def get_open_chat(user_id):
    return db.execute("""
        SELECT * FROM support_chats
        WHERE user_id = ? AND status = 'Открыт'
        ORDER BY id DESC LIMIT 1
    """, (user_id,)).fetchone()


def start_support(chat_id, username):
    chat = get_open_chat(chat_id)
    if chat:
        support_mode.add(chat_id)
        send(
            chat_id,
            f"У тебя уже есть открытое обращение №{chat['id']}.\n\n"
            "Напиши сообщение, и оно будет отправлено поддержке.\n"
            "Для завершения нажми «Закрыть обращение».",
            [["Закрыть обращение"], ["В меню"]]
        )
        return

    cursor = db.execute(
        "INSERT INTO support_chats (user_id, username) VALUES (?, ?)",
        (chat_id, username)
    )
    db.commit()
    ticket_id = cursor.lastrowid
    support_mode.add(chat_id)

    send(
        chat_id,
        f"Обращение №{ticket_id} создано.\n\n"
        "Напиши свой вопрос, или перейди напрямую в чат с менеджером:\n"
        f"https://t.me{SECOND_BOT_USERNAME}",
        [["Закрыть обращение"], ["В меню"]]
    )

    send(
        ADMIN_ID,
        "НОВОЕ ОБРАЩЕНИЕ В ПОДДЕРЖКУ\n\n"
        f"Номер обращения: {ticket_id}\n"
        f"Клиент: @{username}\n"
        f"ID клиента: {chat_id}\n\n"
        f"Ответить: /reply {ticket_id} текст\n"
        f"Закрыть: /close {ticket_id}"
    )


def client_support_message(chat_id, message):
    chat = get_open_chat(chat_id)
    if not chat:
        support_mode.discard(chat_id)
        send(chat_id, "Обращение не найдено. Открой поддержку заново.")
        return

    db.execute(
        "INSERT INTO support_messages (chat_id, sender, message) VALUES (?, ?, ?)",
        (chat["id"], "client", message)
    )
    db.commit()

    send(
        ADMIN_ID,
        f"СООБЩЕНИЕ В ПОДДЕРЖКУ №{chat['id']}\n\n"
        f"От клиента ID {chat_id}:\n\n{message}\n\n"
        f"Ответить: /reply {chat['id']} текст"
    )
    send(chat_id, "Сообщение отправлено поддержке.")


def close_client_support(chat_id):
    chat = get_open_chat(chat_id)
    if not chat:
        support_mode.discard(chat_id)
        send(chat_id, "У тебя нет открытых обращений.")
        return

    db.execute("UPDATE support_chats SET status = 'Закрыт' WHERE id = ?", (chat["id"],))
    db.commit()
    support_mode.discard(chat_id)
    send(chat_id, "Обращение закрыто. Спасибо за обращение!")
    send(ADMIN_ID, f"Клиент закрыл обращение №{chat['id']}.")


# =====================================
# АДМИНИСТРАТОР
# =====================================

def admin_command(chat_id, text):
    if chat_id != ADMIN_ID:
