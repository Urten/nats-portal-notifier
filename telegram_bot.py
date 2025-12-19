import telebot
import sqlite3
import os
from dotenv import load_dotenv
from scraper import ApprenticeshipScraper

# Initialize scraper for cached data
scraper = ApprenticeshipScraper()

# Load environment variables
load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Initialize bot
bot = telebot.TeleBot(BOT_TOKEN)

# Database setup
def init_db():
    conn = sqlite3.connect('bot_users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER PRIMARY KEY,
            registered BOOLEAN DEFAULT 1,
            state_name TEXT
        )
    ''')
    # Add state_name column if it doesn't exist (for migration)
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN state_name TEXT')
    except sqlite3.OperationalError:
        # Column already exists
        pass
    conn.commit()
    conn.close()

def save_user(chat_id):
    conn = sqlite3.connect('bot_users.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (chat_id, registered) VALUES (?, ?)', (chat_id, 1))
    conn.commit()
    conn.close()

def save_user_state(chat_id, state_name):
    conn = sqlite3.connect('bot_users.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET state_name = ? WHERE chat_id = ?', (state_name, chat_id))
    conn.commit()
    conn.close()

def get_user_state(chat_id):
    conn = sqlite3.connect('bot_users.db')
    cursor = conn.cursor()
    cursor.execute('SELECT state_name FROM users WHERE chat_id = ?', (chat_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result and result[0] else None

def is_user_registered(chat_id):
    conn = sqlite3.connect('bot_users.db')
    cursor = conn.cursor()
    cursor.execute('SELECT registered FROM users WHERE chat_id = ?', (chat_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

# Get available states from cached data
def get_available_states():
    return scraper.get_available_states()

# Get apprenticeships by state from cached data
def get_apprenticeships_by_state(state):
    return scraper.get_apprenticeships_by_state(state)

# Bot commands
@bot.message_handler(commands=['start'])
def handle_start(message):
    chat_id = message.chat.id

    # Save user to database
    save_user(chat_id)

    # Send welcome message
    welcome_text = """Registration successful!

Please select your state using the command:
/select STATE_NAME

(Use state name in CAPS only, e.g., /select GUJARAT)

Available states: """ + ', '.join(get_available_states())

    bot.reply_to(message, welcome_text)

@bot.message_handler(commands=['select'])
def handle_select(message):
    chat_id = message.chat.id

    # Check if user is registered
    if not is_user_registered(chat_id):
        bot.reply_to(message, "Please use /start to register first.")
        return

    try:
        # Extract state from command
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "Please provide a state name. Usage: /select STATE_NAME")
            return

        state_name = command_parts[1].upper()

        # Get apprenticeships for the state
        matching_jobs = get_apprenticeships_by_state(state_name)

        if not matching_jobs:
            bot.reply_to(message, f"Sorry, there is no listing for {state_name}.")
            return

        # Save the selected state for this user
        save_user_state(chat_id, state_name)

        # Format response
        response = f"Apprenticeships available in {state_name}:\n\n"
        for i, (location, url) in enumerate(matching_jobs, 1):
            response += f"{i}. {location}\n🔗 {url}\n\n"

        # Send response (Telegram has message length limits, so we might need to split if too long)
        if len(response) > 4096:  # Telegram's max message length
            # Split into chunks
            chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
            for chunk in chunks:
                bot.reply_to(message, chunk)
        else:
            bot.reply_to(message, response)

    except Exception as e:
        bot.reply_to(message, f"An error occurred: {str(e)}")

@bot.message_handler(commands=['status'])
def handle_status(message):
    chat_id = message.chat.id

    # Check if user is registered
    if not is_user_registered(chat_id):
        bot.reply_to(message, "Please use /start to register first.")
        return

    # Get user's selected state
    user_state = get_user_state(chat_id)

    if user_state:
        response = f"Your selected state: {user_state}\n\n"
        response += "You can change your state using: /select NEW_STATE_NAME"
    else:
        response = "You haven't selected a state yet.\n\n"
        response += "Please select your state using: /select STATE_NAME\n\n"
        response += f"Available states: {', '.join(get_available_states())}"

    bot.reply_to(message, response)

# Initialize database on startup
init_db()

# Start the bot
if __name__ == '__main__':
    print("Bot is running...")
    bot.polling()
