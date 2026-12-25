import sqlite3
import time
import random
import requests
import hmac
import hashlib

# =====================================
# APEX BOT 2.0
# =====================================

TOKEN = "9294875776:AAEiSo3I8x1pu5KGpnNtU8wQ_XKuFYcxpEk"
ADMIN_ID = 1466471916
GROUP_ID = -1001234567890
SECOND_BOT_USERNAME = "ApexPresentaion01bot"

# Одинаковый секрет в обоих ботах!
SHARED_SECRET = "158369"

API = f"https://api.telegram.org/bot{TOKEN.strip()}/"
session = requests.Session()

db = sqlite3.connect("apex.db", timeout=30)
db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")

db.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT UNIQUE,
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
db.commit()

users = {}

TARIFFS = [
    "ECONOMY — 150 ₽",
    "OPTIMA — 350 ₽",
    "PREMIUM — 800 ₽",
    "APEX PROJECT — 3000–5000 ₽"
]


# =====================================
# TELEGRAM API
# =====================================

def api(method, data=None):
    r = session.post(API + method, json=data or {}, timeout=(15, 45))
    r.raise_for_status()
    result = r.json()

    if not result.get("ok"):
        raise RuntimeError(result)

    return result["result"]


def send(chat_id, text, keyboard=None):
    data = {"chat_id": chat_id, "text": text}

    if keyboard:
        data["reply_markup"] = {
            "keyboard": keyboard,
            "resize_keyboard": True
        }

    return api("sendMessage", data)


# =====================================
# SECURITY: SUPPORT LINK
# =====================================

def make_support_link(order_number, user_id):
    raw = f"order|{order_number}|{user_id}"

    signature = hmac.new(
        SHARED_SECRET.encode(),
        raw.encode(),
        hashlib.sha256
    ).hexdigest()[:16]

    payload = f"o_{order_number}_{user_id}_{signature}"

    return f"https://t.me/{SECOND_BOT_USERNAME}?start={payload}"


# =====================================
# MENUS
# =====================================

def menu(chat_id):
    send(
        chat_id,
        "APEX — презентации на высшем уровне.\n\nВыбери нужный раздел:",
        [
            ["Оформить заказ"],
            ["Наши услуги", "Мои заказы"],
            ["💬 Поддержка"]
        ]
    )


def admin_menu():
    return [
        ["📦 Все заказы", "📊 Статистика"],
        ["👥 Клиенты", "⚙️ Управление"],
        ["🏠 Меню"]
    ]


def admin_panel():
    send(
        ADMIN_ID,
        "APEX CONTROL\n\nДобро пожаловать в панель администратора.",
        admin_menu()
    )


# =====================================
# SERVICES
# =====================================

def show_services(chat_id):
    send(
        chat_id,
        "УСЛУГИ APEX\n\n"
        "ECONOMY — 150 ₽\n"
        "ИИ-генерация, минимальные ручные правки.\n\n"
        "OPTIMA — 350 ₽\n"
        "Ручная подготовка контента, дизайн Gamma.\n\n"
        "PREMIUM — 800 ₽\n"
        "Индивидуальный дизайн, переходы и детали.\n\n"
        "APEX PROJECT — 3000–5000 ₽\n"
        "Комплексная проектная работа.\n\n"
        "Цены действуют при заказе за неделю и более до сдачи."
    )


# =====================================
# ORDER SYSTEM
# =====================================

def generate_order_number():
    while True:
        number = f"APEX-{random.randint(100000, 999999)}"

        exists = db.execute(
            "SELECT 1 FROM orders WHERE order_number=?",
            (number,)
        ).fetchone()

        if not exists:
            return number


def start_order(chat_id, username):
    users[chat_id] = {
        "step": "tariff",
        "username": username,
        "data": {}
    }

    send(
        chat_id,
        "ОФОРМЛЕНИЕ ЗАКАЗА\n\nВыбери тариф:",
        [[x] for x in TARIFFS] + [["Отмена"]]
    )


def ask_next(chat_id):
    step = users[chat_id]["step"]

    questions = {
        "subject": "1/4. По какому предмету нужна работа?",
        "topic": "2/4. Напиши тему презентации или проекта.",
        "deadline": "3/4. Когда нужно сдать работу?",
        "details": (
            "4/4. Дополнительные пожелания:\n"
            "Количество слайдов, требования и стиль.\n\n"
            "Если пожеланий нет, напиши: Нет."
        )
    }

    send(chat_id, questions[step], [["Отмена"]])


def save_order(chat_id):
    user = users[chat_id]
    data = user["data"]

    number = generate_order_number()

    db.execute("""
        INSERT INTO orders (
            order_number, user_id, username,
            tariff, subject, topic, deadline, details
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        number,
        chat_id,
        user["username"],
        data["tariff"],
        data["subject"],
        data["topic"],
        data["deadline"],
        data["details"]
    ))

    db.commit()
    users.pop(chat_id)

    link = make_support_link(number, chat_id)

    card = (
        f"ЗАЯВКА {number}\n"
        f"Клиент: @{user['username']} [ID:{chat_id}]\n"
        f"Тариф: {data['tariff']}\n"
        f"Предмет: {data['subject']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n"
        f"Пожелания: {data['details']}\n"
        f"Статус: Новая"
    )

    send(
        chat_id,
        "СПАСИБО ЗА ЗАКАЗ!\n\n"
        f"Номер: {number}\n"
        f"Тариф: {data['tariff']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n\n"
        "Чат с менеджером:\n"
        f"{link}"
    )

    try:
        send(GROUP_ID, card)
    except Exception as e:
        print("GROUP ERROR:", e)

    send(
        ADMIN_ID,
        card + f"\n\nКоманды:\n/accept {number}\n/reject {number}\n/done {number}"
    )

    menu(chat_id)


# =====================================
# CLIENT ORDERS
# =====================================

def my_orders(chat_id):
    rows = db.execute("""
        SELECT * FROM orders
        WHERE user_id=?
        ORDER BY id DESC LIMIT 20
    """, (chat_id,)).fetchall()

    if not rows:
        send(chat_id, "У тебя пока нет заказов.")
        return

    result = "ТВОИ ЗАКАЗЫ\n\n"

    for row in rows:
        result += (
            f"Номер: {row['order_number']}\n"
            f"Тариф: {row['tariff']}\n"
            f"Тема: {row['topic']}\n"
            f"Статус: {row['status']}\n\n"
        )

    send(chat_id, result)


# =====================================
# ADMIN PANEL
# =====================================

def admin_orders():
    rows = db.execute("""
        SELECT order_number, username, tariff, topic, status
        FROM orders ORDER BY id DESC LIMIT 20
    """).fetchall()

    if not rows:
        send(ADMIN_ID, "Заказов пока нет.")
        return

    text = "ПОСЛЕДНИЕ ЗАКАЗЫ\n\n"

    for r in rows:
        text += (
            f"№ {r['order_number']}\n"
            f"Клиент: @{r['username']}\n"
            f"Тариф: {r['tariff']}\n"
            f"Тема: {r['topic']}\n"
            f"Статус: {r['status']}\n\n"
        )

    text += "Подробнее: /order APEX-123456"

    send(ADMIN_ID, text)


def admin_stats():
    total = db.execute(
        "SELECT COUNT(*) FROM orders"
    ).fetchone()[0]

    new = db.execute(
        "SELECT COUNT(*) FROM orders WHERE status='Новая'"
    ).fetchone()[0]

    accepted = db.execute(
        "SELECT COUNT(*) FROM orders WHERE status='Принята'"
    ).fetchone()[0]

    done = db.execute(
        "SELECT COUNT(*) FROM orders WHERE status='Завершена'"
    ).fetchone()[0]

    clients = db.execute(
        "SELECT COUNT(DISTINCT user_id) FROM orders"
    ).fetchone()[0]

    send(
        ADMIN_ID,
        "📊 APEX ANALYTICS\n\n"
        f"Всего заказов: {total}\n"
        f"Новых: {new}\n"
        f"Принятых: {accepted}\n"
        f"Завершённых: {done}\n"
        f"Клиентов: {clients}"
    )


def admin_clients():
    rows = db.execute("""
        SELECT user_id, username, COUNT(*) AS total
        FROM orders
        GROUP BY user_id
        ORDER BY MAX(id) DESC LIMIT 20
    """).fetchall()

    text = "КЛИЕНТЫ APEX\n\n"

    for r in rows:
        text += (
            f"@{r['username']}\n"
            f"ID: {r['user_id']}\n"
            f"Заказов: {r['total']}\n\n"
        )

    send(ADMIN_ID, text if rows else "Клиентов пока нет.")


def admin_command(text):
    parts = text.split()

    if not parts:
        return

    command = parts[0].lower()

    if command == "/admin":
        admin_panel()
        return

    if command == "/order" and len(parts) == 2:
        row = db.execute(
            "SELECT * FROM orders WHERE order_number=?",
            (parts[1].upper(),)
        ).fetchone()

        if not row:
            send(ADMIN_ID, "Заказ не найден.")
            return

        send(
            ADMIN_ID,
            f"ЗАКАЗ {row['order_number']}\n\n"
            f"Клиент: @{row['username']}\n"
            f"ID: {row['user_id']}\n"
            f"Тариф: {row['tariff']}\n"
            f"Предмет: {row['subject']}\n"
            f"Тема: {row['topic']}\n"
            f"Срок: {row['deadline']}\n"
            f"Пожелания: {row['details']}\n"
            f"Статус: {row['status']}\n\n"
            f"/accept {row['order_number']}\n"
            f"/reject {row['order_number']}\n"
            f"/done {row['order_number']}"
        )
        return

    if command in ("/accept", "/reject", "/done") and len(parts) == 2:
        statuses = {
            "/accept": "Принята",
            "/reject": "Отклонена",
            "/done": "Завершена"
        }

        number = parts[1].upper()

        row = db.execute(
            "SELECT * FROM orders WHERE order_number=?",
            (number,)
        ).fetchone()

        if not row:
            send(ADMIN_ID, "Заказ не найден.")
            return

        db.execute(
            "UPDATE orders SET status=? WHERE order_number=?",
            (statuses[command], number)
        )
        db.commit()

        send(
            row["user_id"],
            f"ℹ️ Статус заказа {number} изменён: {statuses[command]}"
        )

        send(ADMIN_ID, f"Статус {number}: {statuses[command]}")
        return

    send(
        ADMIN_ID,
        "Команды:\n"
        "/admin — панель\n"
        "/order APEX-123456 — заказ\n"
        "/accept APEX-123456 — принять\n"
        "/reject APEX-123456 — отклонить\n"
        "/done APEX-123456 — завершить"
    )


# =====================================
# MESSAGE HANDLER
# =====================================

def handle_message(msg):
    chat_id = msg["chat"]["id"]
    text = msg.get("text", "").strip()

    username = msg.get("from", {}).get("username") or "без_username"

    if chat_id == ADMIN_ID:
        if text == "📦 Все заказы":
            admin_orders()
        elif text == "📊 Статистика":
            admin_stats()
        elif text == "👥 Клиенты":
            admin_clients()
        elif text == "⚙️ Управление":
            send(
                ADMIN_ID,
                "УПРАВЛЕНИЕ APEX\n\n"
                "/order APEX-123456 — посмотреть заказ\n"
                "/accept APEX-123456 — принять\n"
                "/reject APEX-123456 — отклонить\n"
                "/done APEX-123456 — завершить"
            )
        elif text == "🏠 Меню":
            admin_panel()
        elif text.startswith("/"):
            admin_command(text)
        return

    if chat_id < 0:
        return

    if text.startswith("/start"):
        menu(chat_id)
        return

    if text == "Оформить заказ":
        start_order(chat_id, username)
        return

    if text == "Наши услуги":
        show_services(chat_id)
        return

    if text == "Мои заказы":
        my_orders(chat_id)
        return

    if text == "💬 Поддержка":
        send(
            chat_id,
            "Служба поддержки APEX:\n"
            f"https://t.me/{SECOND_BOT_USERNAME}"
        )
        return

    if chat_id in users:
        user = users[chat_id]

        if text == "Отмена":
            users.pop(chat_id, None)
            menu(chat_id)
            return

        user["username"] = username

        if user["step"] == "tariff":
            if text not in TARIFFS:
                send(chat_id, "Выбери тариф кнопкой.")
                return

            user["data"]["tariff"] = text
            user["step"] = "subject"

        elif user["step"] == "subject":
            user["data"]["subject"] = text
            user["step"] = "topic"

        elif user["step"] == "topic":
            user["data"]["topic"] = text
            user["step"] = "deadline"

        elif user["step"] == "deadline":
            user["data"]["deadline"] = text
            user["step"] = "details"

        elif user["step"] == "details":
            user["data"]["details"] = text
            save_order(chat_id)
            return

        ask_next(chat_id)
        return

    menu(chat_id)


# =====================================
# START
# =====================================

print("APEX BOT STARTED", flush=True)

offset = 0

while True:
    try:
        updates = api(
            "getUpdates",
            {
                "offset": offset,
                "timeout": 25,
                "allowed_updates": ["message"]
            }
        )

        for update in updates:
            offset = update["update_id"] + 1

            if "message" in update:
                try:
                    handle_message(update["message"])
                except Exception as e:
                    print("MESSAGE ERROR:", repr(e), flush=True)

    except Exception as e:
        print("BOT ERROR:", repr(e), flush=True)
        time.sleep(5)
