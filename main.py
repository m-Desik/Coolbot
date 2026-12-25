import sqlite3
import time
import requests

print("=== APEX BOT ===")

# ДАННЫЕ БОТА
TOKEN = "9294875776:AAEiSo3I8x1pu5KGpnNtU8wQ_XKuFYcxpEk"
ADMIN_ID = "1466471916"

TOKEN = TOKEN.strip()
ADMIN_ID = str(ADMIN_ID).strip()

if not TOKEN or not ADMIN_ID.isdigit():
    raise ValueError("Проверь TOKEN и ADMIN_ID")

ADMIN_ID = int(ADMIN_ID)

# TELEGRAM API
API = f"https://api.telegram.org/bot{TOKEN}/"

# БАЗА ДАННЫХ
db = sqlite3.connect("apex.db")

db.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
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

# ТАБЛИЦА ПОДДЕРЖКИ
db.execute("""
CREATE TABLE IF NOT EXISTS support_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT,
    message TEXT NOT NULL,
    status TEXT DEFAULT 'Открыто',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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


# TELEGRAM API FUNCTION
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


# SEND MESSAGE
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


# MAIN MENU
def menu(chat_id):
    keyboard = [
        ["Оформить заказ"],
        ["Наши услуги", "Мои заказы"],
        ["💬 Поддержка"]
    ]

    send(
        chat_id,
        "APEX — презентации на высшем уровне.",
        keyboard
    )


# START ORDER
def start_order(chat_id):
    users[chat_id] = {"step": "tariff"}

    keyboard = [[x] for x in TARIFFS]
    keyboard.append(["Отмена"])

    send(chat_id, "Выбери тариф:", keyboard)


# SUPPORT MESSAGE
def support_message(chat_id, username, message):
    cursor = db.execute("""
        INSERT INTO support_messages
        (user_id, username, message)
        VALUES (?, ?, ?)
    """, (chat_id, username, message))

    db.commit()
    ticket_id = cursor.lastrowid

    send(
        chat_id,
        f"Обращение №{ticket_id} отправлено в поддержку APEX. "
        "Ожидай ответа."
    )

    admin_text = (
        f"💬 НОВОЕ ОБРАЩЕНИЕ №{ticket_id}\n\n"
        f"Клиент: @{username or 'без username'}\n"
        f"ID: {chat_id}\n\n"
        f"Сообщение:\n{message}\n\n"
        f"Ответить:\n/reply {ticket_id} Текст ответа\n"
        f"Закрыть:\n/close {ticket_id}"
    )

    send(ADMIN_ID, admin_text)


# NEXT QUESTION
def ask_next(chat_id):
    user = users[chat_id]

    questions = {
        "subject": "По какому предмету нужна работа?",
        "topic": "Напиши тему презентации или проекта.",
        "deadline": "Когда нужно сдать работу?",
        "details": "Опиши пожелания и дополнительные требования."
    }

    step = user["step"]

    if step in questions:
        send(chat_id, questions[step], [["Отмена"]])

    elif step == "confirm":
        text = (
            "Проверь заявку:\n\n"
            f"Тариф: {user['tariff']}\n"
            f"Предмет: {user['subject']}\n"
            f"Тема: {user['topic']}\n"
            f"Срок: {user['deadline']}\n"
            f"Пожелания: {user['details']}\n\n"
            "Отправить заказ?"
        )

        send(
            chat_id,
            text,
            [["Подтвердить"], ["Отмена"]]
        )


# SAVE ORDER
def save_order(chat_id, username):
    user = users[chat_id]

    cursor = db.execute("""
        INSERT INTO orders
        (user_id, username, tariff, subject, topic, deadline, details)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        chat_id,
        username,
        user["tariff"],
        user["subject"],
        user["topic"],
        user["deadline"],
        user["details"]
    ))

    db.commit()
    order_id = cursor.lastrowid

    send(
        chat_id,
        f"Заявка №{order_id} отправлена! Ожидай ответа администратора."
    )

    admin_text = (
        f"НОВЫЙ ЗАКАЗ №{order_id}\n\n"
        f"Клиент: @{username or 'без username'}\n"
        f"ID: {chat_id}\n"
        f"Тариф: {user['tariff']}\n"
        f"Предмет: {user['subject']}\n"
        f"Тема: {user['topic']}\n"
        f"Срок: {user['deadline']}\n"
        f"Пожелания: {user['details']}\n\n"
        f"Принять: /accept {order_id}\n"
        f"Отклонить: /reject {order_id}"
    )

    send(ADMIN_ID, admin_text)
    users.pop(chat_id, None)


# ADMIN COMMANDS
def admin_command(chat_id, text):
    if chat_id != ADMIN_ID:
        send(chat_id, "Нет доступа.")
        return

    parts = text.split()

    if not parts:
        return

    # СПИСОК ЗАКАЗОВ
    if parts[0] == "/orders":
        rows = db.execute("""
            SELECT id, tariff, topic, status
            FROM orders ORDER BY id DESC LIMIT 10
        """).fetchall()

        if not rows:
            send(chat_id, "Заказов пока нет.")
            return

        result = "ПОСЛЕДНИЕ ЗАКАЗЫ:\n\n"

        for row in rows:
            result += (
                f"№{row[0]} | {row[1]}\n"
                f"Тема: {row[2]}\n"
                f"Статус: {row[3]}\n\n"
            )

        send(chat_id, result)
        return

    # ОТВЕТ КЛИЕНТУ
    if parts[0] == "/reply":
        if len(parts) < 3 or not parts[1].isdigit():
            send(chat_id, "Формат: /reply ID текст ответа")
            return

        ticket_id = int(parts[1])
        reply_text = " ".join(parts[2:])

        row = db.execute(
            "SELECT user_id, status FROM support_messages WHERE id = ?",
            (ticket_id,)
        ).fetchone()

        if not row:
            send(chat_id, "Обращение не найдено.")
            return

        if row[1] == "Закрыто":
            send(chat_id, "Обращение уже закрыто.")
            return

        try:
            send(
                row[0],
                f"💬 Ответ поддержки APEX:\n\n{reply_text}"
            )

            db.execute(
                "UPDATE support_messages SET status = 'В работе' WHERE id = ?",
                (ticket_id,)
            )
            db.commit()

            send(chat_id, f"Ответ на обращение №{ticket_id} отправлен.")

        except Exception as error:
            send(chat_id, f"Ошибка отправки: {error}")

        return

    # ЗАКРЫТИЕ ОБРАЩЕНИЯ
    if parts[0] == "/close":
        if len(parts) != 2 or not parts[1].isdigit():
            send(chat_id, "Формат: /close ID")
            return

        ticket_id = int(parts[1])

        cursor = db.execute(
            "UPDATE support_messages SET status = 'Закрыто' WHERE id = ?",
            (ticket_id,)
        )

        db.commit()

        if cursor.rowcount == 0:
            send(chat_id, "Обращение не найдено.")
        else:
            send(chat_id, f"Обращение №{ticket_id} закрыто.")

        return

    # ПРИНЯТИЕ И ОТКЛОНЕНИЕ ЗАКАЗОВ
    if parts[0] in ("/accept", "/reject"):
        if len(parts) != 2 or not parts[1].isdigit():
            send(chat_id, "Формат: /accept 1 или /reject 1")
            return

        order_id = int(parts[1])

        row = db.execute(
            "SELECT user_id, status FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()

        if not row:
            send(chat_id, "Заказ не найден.")
            return

        if row[1] != "Новая":
            send(chat_id, "Этот заказ уже обработан.")
            return

        if parts[0] == "/accept":
            status = "Принят"
            message = f"Твоя заявка №{order_id} принята!"
        else:
            status = "Отклонён"
            message = f"К сожалению, заявка №{order_id} отклонена."

        db.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id)
        )

        db.commit()

        send(row[0], message)
        send(chat_id, f"Заказ №{order_id}: {status}.")
        return

    send(
        chat_id,
        "Команды:\n"
        "/orders — заказы\n"
        "/accept ID — принять заказ\n"
        "/reject ID — отклонить заказ\n"
        "/reply ID текст — ответить клиенту\n"
        "/close ID — закрыть обращение"
    )


# HANDLE MESSAGE
def handle(message):
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()

    username = message.get(
        "from", {}
    ).get("username", "")

    if not text:
        return

    if text.startswith("/"):
        command = text.split()[0].split("@")[0]

        if command == "/start":
            users.pop(chat_id, None)
            menu(chat_id)

        elif command == "/id":
            send(chat_id, f"Твой Telegram ID: {chat_id}")

        else:
            admin_command(chat_id, text)

        return

    if text == "Отмена":
        users.pop(chat_id, None)
        send(chat_id, "Действие отменено.")
        menu(chat_id)
        return

    # SUPPORT BUTTON
    if text == "💬 Поддержка":
        users[chat_id] = {"step": "support"}

        send(
            chat_id,
            "💬 Поддержка APEX\n\n"
            "Напиши свой вопрос одним сообщением. "
            "Администратор получит его и ответит тебе.",
            [["Отмена"]]
        )
        return

    # SUPPORT MESSAGE
    if chat_id in users and users[chat_id]["step"] == "support":
        support_message(chat_id, username, text)
        users.pop(chat_id, None)
        menu(chat_id)
        return

    if text == "Оформить заказ":
        start_order(chat_id)
        return

    if text == "Наши услуги":
        send(
            chat_id,
            "ECONOMY — 150 ₽\n"
            "OPTIMA — 350 ₽\n"
            "PREMIUM — 800 ₽\n"
            "APEX PROJECT — 3000–5000 ₽"
        )
        return

    if text == "Мои заказы":
        rows = db.execute(
            "SELECT id, tariff, topic, status FROM orders "
            "WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (chat_id,)
        ).fetchall()

        if not rows:
            send(chat_id, "У тебя пока нет заказов.")
        else:
            result = "ТВОИ ЗАКАЗЫ:\n\n"

            for row in rows:
                result += (
                    f"№{row[0]} | {row[1]}\n"
                    f"Тема: {row[2]}\n"
                    f"Статус: {row[3]}\n\n"
                )

            send(chat_id, result)

        return

    if chat_id not in users:
        menu(chat_id)
        return

    user = users[chat_id]
    step = user["step"]

    if step == "tariff":
        if text not in TARIFFS:
            send(chat_id, "Выбери тариф кнопкой.")
            return

        user["tariff"] = text
        user["step"] = "subject"

    elif step == "subject":
        user["subject"] = text
        user["step"] = "topic"

    elif step == "topic":
        user["topic"] = text
        user["step"] = "deadline"

    elif step == "deadline":
        user["deadline"] = text
        user["step"] = "details"

    elif step == "details":
        user["details"] = text
        user["step"] = "confirm"

    elif step == "confirm":
        if text == "Подтвердить":
            save_order(chat_id, username)
            return

        send(chat_id, "Нажми «Подтвердить» или «Отмена».")
        return

    ask_next(chat_id)


# START BOT
print("APEX BOT запущен!")

offset = 0

while True:
    try:
        updates = api("getUpdates", {
            "offset": offset,
            "timeout": 25
        })

        for update in updates:
            offset = update["update_id"] + 1

            if "message" in update:
                try:
                    handle(update["message"])
                except Exception as error:
                    print("Ошибка обработки:", error)

    except KeyboardInterrupt:
        print("Бот остановлен.")
        break

    except Exception as error:
        print("Ошибка соединения:", error)
        time.sleep(5)

db.close()
