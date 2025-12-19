# Apprenticeship Notification System

A comprehensive system for scraping NATS (National Apprenticeship Training Scheme) data and providing Telegram bot notifications for apprenticeships by state.

## Architecture

### Files
- **`main.py`** - Entry point with usage instructions
- **`scraper.py`** - `ApprenticeshipScraper` class for data collection and caching
- **`telegram_bot.py`** - Telegram bot with user registration and state-based queries
- **`update_scheduler.py`** - Daily data update scheduler
- **`.env`** - Bot token configuration

### Databases
- **`apprenticeships.db`** - Cached apprenticeship data with locations and URLs
- **`bot_users.db`** - Telegram bot user registrations

## Features

### Data Scraping
- Scrapes 80+ apprenticeship listings from NATS portal
- Extracts location details (STATE-CITY-PINCODE format)
- Caches data in SQLite database
- Automatic cache validation (24-hour expiry)

### Telegram Bot
- User registration with chat ID storage
- State-based apprenticeship queries
- Direct links to apprenticeship pages
- **Automatic Notifications**: Users get notified when new apprenticeships are available in their selected state
- Available states: ANDHRA PRADESH, GUJARAT, MAHARASHTRA, etc.

### Automation
- Daily data updates via scheduler script
- Configurable update intervals
- Comprehensive logging
- **Smart Notifications**: Only sends notifications for genuinely new listings

## Setup & Usage

### Automated Linux Setup (Recommended)
For Linux systems, use the automated setup script:
```bash
# Make script executable and run
chmod +x setup_linux.sh
./setup_linux.sh
```

The script will:
- ✅ Check system requirements
- ✅ Create Python virtual environment
- ✅ Install dependencies
- ✅ Set up cron jobs for daily updates
- ✅ Create systemd service for bot
- ✅ Test the complete setup

### Manual Setup

#### 1. Initial Setup
```bash
# Install dependencies
pip install python-dotenv pyTelegramBotAPI

# Create .env file with your credentials
BOT_TOKEN=your_telegram_bot_token_here
NATS_SESSION_ID=your_session_id_here
```

#### 2. Run Initial Data Scrape
```bash
python scraper.py
```

#### 3. Start Telegram Bot
```bash
python telegram_bot.py
```

#### 4. Schedule Daily Updates

**Linux/Mac (using cron):**
```bash
# Edit crontab
crontab -e

# Add this line for daily updates at 2 AM
0 2 * * * cd /path/to/project && /path/to/venv/bin/python update_scheduler.py
```

**Windows (Task Scheduler):**
Create a daily task to run: `python update_scheduler.py`

### Linux Service Management
After running `setup_linux.sh`, manage the bot service:
```bash
# Start the bot service
sudo systemctl start nats-telegram-bot

# Check status
sudo systemctl status nats-telegram-bot

# View logs
sudo journalctl -u nats-telegram-bot -f

# Stop service
sudo systemctl stop nats-telegram-bot

# Restart service
sudo systemctl restart nats-telegram-bot
```

## Bot Commands

- **`/start`** - Register and see available states
- **`/select STATE_NAME`** - Get apprenticeships for a state (use CAPS)
- **`/status`** - Check your currently selected state

## Example Usage

### Bot Interaction
```
/start
→ Registration successful! Please select your state using /select STATE_NAME
→ Available states: GUJARAT, MAHARASHTRA, TAMIL NADU...

/select GUJARAT
→ Apprenticeships available in GUJARAT:
→ 1. GUJARAT-AHMEDABAD-380015
→ 🔗 https://nats.education.gov.in/student_module/view_apprenticeship.php?id=2046094
→ ...

/status
→ Your selected state: GUJARAT
→ You can change your state using: /select NEW_STATE_NAME
```

### Automatic Notifications
When new apprenticeships are added for GUJARAT:
```
🆕 New Apprenticeships Available in GUJARAT!

2 new opportunity(ies) found:

1. GUJARAT-SURAT-395001
🔗 https://nats.education.gov.in/.../view_apprenticeship.php?id=123

2. GUJARAT-VADODARA-390010
🔗 https://nats.education.gov.in/.../view_apprenticeship.php?id=456

Use /select GUJARAT to see all listings
```

## Database Schema

### apprenticeships table
```sql
CREATE TABLE apprenticeships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    location TEXT NOT NULL,
    url TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### bot_users table
```sql
CREATE TABLE users (
    chat_id INTEGER PRIMARY KEY,
    registered BOOLEAN DEFAULT 1,
    state_name TEXT
);
```

### data_versions table (for notification tracking)
```sql
CREATE TABLE data_versions (
    state TEXT PRIMARY KEY,
    last_count INTEGER NOT NULL DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### user_notifications table (prevents duplicate notifications)
```sql
CREATE TABLE user_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    apprenticeship_id INTEGER NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(chat_id, apprenticeship_id)
);
```

## Configuration

- **Cache Validity**: 24 hours (configurable in `scraper.py`)
- **Bot Token**: Stored in `.env` file
- **Database Path**: `apprenticeships.db` and `bot_users.db`
- **Log Files**: `update_scheduler.log`

## System Requirements

- Python 3.7+
- Internet connection for scraping
- Telegram Bot Token (from @BotFather)

## Troubleshooting

- **Bot not responding**: Check bot token in `.env`
- **No data**: Run `python scraper.py` to populate cache
- **Old data**: Run `python update_scheduler.py` to refresh
- **Import errors**: Ensure all dependencies are installed

## Security Notes

- Bot token is stored in `.env` (not committed to git)
- Session cookies are hardcoded for NATS access
- Database files contain cached public data only
