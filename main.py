
import sqlite3
import time
import random
import requests

print("=== APEX BOT ===")

# =====================================
# НАСТРОЙКИ
# =====================================

TOKEN = "9294875776:AAEiSo3I8x1pu5KGpnNtU8wQ_XKuFYcxpEk"
ADMIN_ID = 1466471916

TOKEN = TOKEN.strip()

if not TOKEN or TOKEN == "ВСТАВЬ_НОВЫЙ_ТОКЕН":
    raise ValueError("Вставь токен Telegram-бота")

API = f"https://api.telegram.org/bot{TOKEN}/"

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

columns = [
    row["name"]
    for row in db.execute("PRAGMA table_info(orders)").fetchall()
]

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
# ТАРИФЫ
# =====================================

TARIFFS = [
    "ECONOMY — 150 ₽",
    "OPTIMA — 350 ₽",
    "PREMIUM — 800 ₽",
    "APEX PROJECT — 3000–5000 ₽"
]

# =====================================
# СОСТОЯНИЕ ПОЛЬЗОВАТЕЛЕЙ
# =====================================

users = {}
support_mode = set()

# =====================================
# TELEGRAM API
# =====================================

def api(method, data=None):
    response = requests.post(
        API + method,
        json=data or {},
        timeout=(15, 45)
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(result)

    return result["result"]


def send(chat_id, text, keyboard=None):
    data = {
        "chat_id": chat_id,
        "text": text
    }

    if keyboard:
        data["reply_markup"] = {
            "keyboard": keyboard,
            "resize_keyboard": True
        }

    api("sendMessage", data)


def username_of(user):
    return user.get("username") or "без username"


# =====================================
# ГЛАВНОЕ МЕНЮ
# =====================================

def menu(chat_id):
    keyboard = [
        ["Оформить заказ"],
        ["Наши услуги", "Мои заказы"],
        ["💬 Поддержка"]
    ]

    send(
        chat_id,
        "APEX — презентации на высшем уровне.\n\n"
        "Выбери нужный раздел:",
        keyboard
    )


# =====================================
# НАШИ УСЛУГИ
# =====================================

def show_services(chat_id):
    text = (
        "УСЛУГИ APEX\n\n"
        "ECONOMY — 150 ₽\n"
        "ИИ-генерация, минимальные ручные правки.\n\n"
        "OPTIMA — 350 ₽\n"
        "Контент подбирается и пишется вручную, "
        "Gamma используется для дизайна.\n\n"
        "PREMIUM — 800 ₽\n"
        "Ручная работа, индивидуальный дизайн, "
        "переходы и детали.\n\n"
        "APEX PROJECT — 3000–5000 ₽\n"
        "Комплексная работа: презентация, документ "
        "проекта, анкета и информационная брошюра.\n\n"
        "Указанные цены действуют при заказе "
        "за неделю и более до сдачи.\n"
        "Условия срочности уточняются при оформлении."
    )

    send(chat_id, text)


# =====================================
# СЛУЧАЙНЫЙ НОМЕР ЗАКАЗА
# =====================================

def generate_order_number():
    while True:
        number = f"APEX-{random.randint(100000, 999999)}"

        exists = db.execute(
            "SELECT id FROM orders WHERE order_number = ?",
            (number,)
        ).fetchone()

        if not exists:
            return number


# =====================================
# ОФОРМЛЕНИЕ ЗАКАЗА
# =====================================

def start_order(chat_id):
    users[chat_id] = {
        "step": "tariff",
        "data": {}
    }

    keyboard = [[tariff] for tariff in TARIFFS]
    keyboard.append(["Отмена"])

    send(
        chat_id,
        "ОФОРМЛЕНИЕ ЗАКАЗА\n\n"
        "Выбери подходящий тариф:",
        keyboard
    )


def ask_next(chat_id):
    user = users.get(chat_id)

    if not user:
        return

    step = user["step"]

    if step == "subject":
        send(
            chat_id,
            "1/4. По какому предмету нужна работа?",
            [["Отмена"]]
        )

    elif step == "topic":
        send(
            chat_id,
            "2/4. Напиши тему презентации или проекта.",
            [["Отмена"]]
        )

    elif step == "deadline":
        send(
            chat_id,
            "3/4. Когда нужно сдать работу?\n"
            "Например: 15 января.",
            [["Отмена"]]
        )

    elif step == "details":
        send(
            chat_id,
            "4/4. Дополнительные пожелания:\n"
            "Количество слайдов, требования учителя, "
            "стиль оформления и другие детали.\n\n"
            "Если пожеланий нет, напиши: Нет.",
            [["Отмена"]]
        )


def save_order(chat_id, user):
    data = user["data"]

    while True:
        number = generate_order_number()

        try:
            db.execute("""
                INSERT INTO orders (
                    order_number,
                    user_id,
                    username,
                    tariff,
                    subject,
                    topic,
                    deadline,
                    details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                number,
                chat_id,
                user.get("username"),
                data["tariff"],
                data["subject"],
                data["topic"],
                data["deadline"],
                data["details"]
            ))

            db.commit()
            break

        except sqlite3.IntegrityError:
            continue

    users.pop(chat_id, None)

    send(
        chat_id,
        "СПАСИБО ЗА ЗАКАЗ!\n\n"
        "Твоя заявка успешно оформлена.\n\n"
        f"Номер заказа: {number}\n"
        f"Тариф: {data['tariff']}\n"
        f"Предмет: {data['subject']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n\n"
        "Мы скоро свяжемся с тобой!"
    )

    send(
        ADMIN_ID,
        "НОВЫЙ ЗАКАЗ APEX\n\n"
        f"Номер: {number}\n"
        f"Клиент: {user.get('username') or 'без username'}\n"
        f"ID клиента: {chat_id}\n"
        f"Тариф: {data['tariff']}\n"
        f"Предмет: {data['subject']}\n"
        f"Тема: {data['topic']}\n"
        f"Срок: {data['deadline']}\n"
        f"Пожелания: {data['details']}\n\n"
        f"Принять: /accept {number}\n"
        f"Отклонить: /reject {number}"
    )

    # Возвращаем клиента в главное меню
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
        SELECT *
        FROM support_chats
        WHERE user_id = ? AND status = 'Открыт'
        ORDER BY id DESC
        LIMIT 1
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

    cursor = db.execute("""
        INSERT INTO support_chats (user_id, username)
        VALUES (?, ?)
    """, (chat_id, username))

    db.commit()

    ticket_id = cursor.lastrowid

    support_mode.add(chat_id)

    send(
        chat_id,
        f"Обращение №{ticket_id} создано.\n\n"
        "Напиши свой вопрос одним или несколькими сообщениями.\n"
        "Оператор ответит здесь, через этого бота.",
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

    db.execute("""
        INSERT INTO support_messages (chat_id, sender, message)
        VALUES (?, ?, ?)
    """, (chat["id"], "client", message))

    db.commit()

    send(
        ADMIN_ID,
        f"СООБЩЕНИЕ В ПОДДЕРЖКУ №{chat['id']}\n\n"
        f"От клиента ID {chat_id}:\n\n"
        f"{message}\n\n"
        f"Ответить: /reply {chat['id']} текст"
    )

    send(chat_id, "Сообщение отправлено поддержке.")


def close_client_support(chat_id):
    chat = get_open_chat(chat_id)

    if not chat:
        support_mode.discard(chat_id)
        send(chat_id, "У тебя нет открытых обращений.")
        return

    db.execute("""
        UPDATE support_chats
        SET status = 'Закрыт'
        WHERE id = ?
    """, (chat["id"],))

    db.commit()

    support_mode.discard(chat_id)

    send(chat_id, "Обращение закрыто. Спасибо за обращение!")

    send(
        ADMIN_ID,
        f"Клиент закрыл обращение №{chat['id']}."
    )


# =====================================
# АДМИНИСТРАТОР
# =====================================

def admin_command(chat_id, text):
    if chat_id != ADMIN_ID:
        return False

    parts = text.split(maxsplit=2)
    command = parts[0].lower()

    if command == "/orders":
        rows = db.execute("""
            SELECT *
            FROM orders
            ORDER BY id DESC
            LIMIT 30
        """).fetchall()

        if not rows:
            send(chat_id, "Заказов пока нет.")
            return True

        answer = "ПОСЛЕДНИЕ ЗАКАЗЫ\n\n"

        for order in rows:
            answer += (
                f"{order['order_number']}\n"
                f"Клиент: {order['username'] or 'без username'}\n"
                f"Тема: {order['topic']}\n"
                f"Тариф: {order['tariff']}\n"
                f"Статус: {order['status']}\n\n"
            )

        send(chat_id, answer)
        return True

    if command in ("/accept", "/reject"):
        if len(parts) < 2:
            send(chat_id, "Укажи номер заказа.")
            return True

        order_number = parts[1].upper()

        if order_number.isdigit():
            order = db.execute("""
                SELECT * FROM orders WHERE id = ?
            """, (int(order_number),)).fetchone()
        else:
            order = db.execute("""
                SELECT * FROM orders WHERE order_number = ?
            """, (order_number,)).fetchone()

        if not order:
            send(chat_id, "Заказ не найден.")
            return True

        if command == "/accept":
            status = "Принят"
            client_text = (
                f"Твой заказ {order['order_number']} принят!\n\n"
                "Скоро мы свяжемся с тобой."
            )
        else:
            status = "Отклонён"
            client_text = (
                f"К сожалению, заказ {order['order_number']} отклонён.\n\n"
                "Если есть вопросы, напиши в поддержку."
            )

        db.execute("""
            UPDATE orders
            SET status = ?
            WHERE id = ?
        """, (status, order["id"]))

        db.commit()

        send(order["user_id"], client_text)
        send(chat_id, f"Заказ {order['order_number']}: {status}.")
        return True

    if command == "/chats":
        rows = db.execute("""
            SELECT *
            FROM support_chats
            WHERE status = 'Открыт'
            ORDER BY id DESC
        """).fetchall()

        if not rows:
            send(chat_id, "Открытых обращений нет.")
            return True

        answer = "ОТКРЫТЫЕ ОБРАЩЕНИЯ\n\n"

        for item in rows:
            answer += (
                f"№{item['id']}\n"
                f"Клиент: {item['username'] or 'без username'}\n"
                f"ID: {item['user_id']}\n"
                f"Ответ: /reply {item['id']} текст\n\n"
            )

        send(chat_id, answer)
        return True

    if command == "/reply":
        if len(parts) < 3:
            send(chat_id, "Формат: /reply НОМЕР текст")
            return True

        ticket_id = parts[1]

        if not ticket_id.isdigit():
            send(chat_id, "Номер обращения должен быть числом.")
            return True

        message = parts[2]

        ticket = db.execute("""
            SELECT *
            FROM support_chats
            WHERE id = ? AND status = 'Открыт'
        """, (int(ticket_id),)).fetchone()

        if not ticket:
            send(chat_id, "Открытое обращение не найдено.")
            return True

        try:
            send(
                ticket["user_id"],
                f"ОТВЕТ ПОДДЕРЖКИ №{ticket_id}\n\n{message}"
            )
        except Exception as error:
            send(chat_id, f"Не удалось отправить ответ: {error}")
            return True

        db.execute("""
            INSERT INTO support_messages (chat_id, sender, message)
            VALUES (?, ?, ?)
        """, (int(ticket_id), "admin", message))

        db.commit()

        send(chat_id, "Ответ отправлен клиенту.")
        return True

    if command == "/close":
        if len(parts) < 2 or not parts[1].isdigit():
            send(chat_id, "Формат: /close НОМЕР")
            return True

        ticket_id = int(parts[1])

        ticket = db.execute("""
            SELECT *
            FROM support_chats
            WHERE id = ? AND status = 'Открыт'
        """, (ticket_id,)).fetchone()

        if not ticket:
            send(chat_id, "Открытое обращение не найдено.")
            return True

        db.execute("""
            UPDATE support_chats
            SET status = 'Закрыт'
            WHERE id = ?
        """, (ticket_id,))

        db.commit()

        support_mode.discard(ticket["user_id"])

        send(ticket["user_id"], "Поддержка закрыла обращение.")
        send(chat_id, f"Обращение №{ticket_id} закрыто.")
        return True

    if command == "/help":
        send(
            chat_id,
            "КОМАНДЫ АДМИНИСТРАТОРА\n\n"
            "/orders — список заказов\n"
            "/accept НОМЕР — принять заказ\n"
            "/reject НОМЕР — отклонить заказ\n"
            "/chats — открытые обращения\n"
            "/reply НОМЕР текст — ответить клиенту\n"
            "/close НОМЕР — закрыть обращение"
        )
        return True

    return False


# =====================================
# ОБРАБОТКА СООБЩЕНИЙ
# =====================================

def handle(message):
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()
    user = message.get("from", {})

    username = username_of(user)

    if not text:
        return

    # Команды администратора
    if chat_id == ADMIN_ID and text.startswith("/"):
        if admin_command(chat_id, text):
            return

    # Команда запуска
    if text == "/start":
        users.pop(chat_id, None)
        support_mode.discard(chat_id)
        menu(chat_id)
        return

    # Отмена оформления заказа
    if text == "Отмена":
        users.pop(chat_id, None)
        send(chat_id, "Оформление заказа отменено.")
        menu(chat_id)
        return

    # Возврат в меню
    if text == "В меню":
        users.pop(chat_id, None)
        support_mode.discard(chat_id)
        menu(chat_id)
        return

    # Поддержка
    if text == "💬 Поддержка":
        users.pop(chat_id, None)
        start_support(chat_id, username)
        return

    if text == "Закрыть обращение":
        close_client_support(chat_id)
        menu(chat_id)
        return

    # Сообщения в поддержку
    if chat_id in support_mode:
        client_support_message(chat_id, text)
        return

    # Главное меню
    if text == "Оформить заказ":
        start_order(chat_id)
        return

    if text == "Наши услуги":
        show_services(chat_id)
        return

    if text == "Мои заказы":
        my_orders(chat_id)
        return

    # Оформление заказа
    if chat_id in users:
        current = users[chat_id]
        step = current["step"]

        if step == "tariff":
            if text not in TARIFFS:
                send(chat_id, "Выбери тариф кнопкой ниже.")
                return

            current["data"]["tariff"] = text
            current["step"] = "subject"
            ask_next(chat_id)
            return

        if step == "subject":
            current["data"]["subject"] = text
            current["step"] = "topic"
            ask_next(chat_id)
            return

        if step == "topic":
            current["data"]["topic"] = text
            current["step"] = "deadline"
            ask_next(chat_id)
            return

        if step == "deadline":
            current["data"]["deadline"] = text
            current["step"] = "details"
            ask_next(chat_id)
            return

        if step == "details":
            current["data"]["details"] = text

            save_order(chat_id, {
                "data": current["data"],
                "username": username
            })

            return

    send(chat_id, "Выбери действие в меню.")
    menu(chat_id)


# =====================================
# ЗАПУСК БОТА
# =====================================

def main():
    print("APEX BOT запущен.")
    print("Ожидание сообщений...")

    offset = None

    while True:
        try:
            data = {
                "timeout": 30
            }

            if offset is not None:
                data["offset"] = offset

            updates = api("getUpdates", data)

            for update in updates:
                offset = update["update_id"] + 1

                if "message" in update:
                    try:
                        handle(update["message"])
                    except Exception as error:
                        print("Ошибка обработки сообщения:", error)

        except KeyboardInterrupt:
            print("Бот остановлен.")
            break

        except Exception as error:
            print("Ошибка Telegram API:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
