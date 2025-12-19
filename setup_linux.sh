#!/bin/bash

# Apprenticeship Notification System - Linux Setup Script
# This script sets up the complete system on Linux including Python environment,
# cron jobs for data updates, and systemd service for the Telegram bot.

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="nats-portal"
VENV_NAME="venv"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_DIR/$VENV_NAME"
PYTHON_EXECUTABLE="python3"
PIP_EXECUTABLE="pip3"

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running on Linux
check_os() {
    if [[ "$OSTYPE" != "linux-gnu"* ]]; then
        log_error "This script is designed for Linux systems only."
        exit 1
    fi
}

# Check for required commands
check_dependencies() {
    local deps=("python3" "pip3" "cron" "systemctl")
    for dep in "${deps[@]}"; do
        if ! command -v "$dep" &> /dev/null; then
            log_error "Required dependency '$dep' is not installed."
            case $dep in
                python3)
                    log_error "Please install Python 3: sudo apt-get install python3 python3-pip"
                    ;;
                pip3)
                    log_error "Please install pip3: sudo apt-get install python3-pip"
                    ;;
                cron)
                    log_error "Please install cron: sudo apt-get install cron"
                    ;;
                systemctl)
                    log_error "This system might not use systemd. Some features may not work."
                    ;;
            esac
            exit 1
        fi
    done
}

# Create Python virtual environment
setup_python_env() {
    log_info "Setting up Python virtual environment..."

    if [ -d "$VENV_DIR" ]; then
        log_warning "Virtual environment already exists at $VENV_DIR"
        read -p "Do you want to recreate it? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            log_info "Using existing virtual environment"
            return
        fi
        rm -rf "$VENV_DIR"
    fi

    log_info "Creating virtual environment..."
    $PYTHON_EXECUTABLE -m venv "$VENV_DIR"

    log_info "Activating virtual environment and installing dependencies..."
    source "$VENV_DIR/bin/activate"
    $PIP_EXECUTABLE install --upgrade pip
    $PIP_EXECUTABLE install python-dotenv pyTelegramBotAPI

    log_success "Python environment setup complete"
}

# Setup cron jobs
setup_cron_jobs() {
    log_info "Setting up cron jobs..."

    # Get the Python executable path from virtual environment
    PYTHON_PATH="$VENV_DIR/bin/python"
    UPDATE_SCRIPT="$PROJECT_DIR/update_scheduler.py"

    # Create cron job entry
    CRON_JOB="0 2 * * * cd $PROJECT_DIR && $PYTHON_PATH $UPDATE_SCRIPT"

    # Check if cron job already exists
    if crontab -l 2>/dev/null | grep -q "$UPDATE_SCRIPT"; then
        log_warning "Cron job for update_scheduler.py already exists"
        return
    fi

    # Add cron job
    (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -

    log_success "Cron job added: Daily data updates at 2 AM"
    log_info "Cron job: $CRON_JOB"
}

# Create systemd service for Telegram bot
setup_systemd_service() {
    log_info "Setting up systemd service for Telegram bot..."

    SERVICE_NAME="nats-telegram-bot"
    SERVICE_FILE="/etc/systemd/system/$SERVICE_NAME.service"
    BOT_SCRIPT="$PROJECT_DIR/telegram_bot.py"
    PYTHON_PATH="$VENV_DIR/bin/python"
    USER=$(whoami)

    # Check if service already exists
    if [ -f "$SERVICE_FILE" ]; then
        log_warning "Systemd service already exists"
        return
    fi

    # Check if we have sudo access
    if ! sudo -n true 2>/dev/null; then
        log_warning "No sudo access. Skipping systemd service setup."
        log_warning "You can manually create the service file or run the bot directly."
        return
    fi

    # Create service file
    sudo tee "$SERVICE_FILE" > /dev/null << EOF
[Unit]
Description=NATS Telegram Bot Service
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$PYTHON_PATH $BOT_SCRIPT
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    # Reload systemd and enable service
    sudo systemctl daemon-reload
    sudo systemctl enable "$SERVICE_NAME"

    log_success "Systemd service created: $SERVICE_NAME"
    log_info "Service file: $SERVICE_FILE"
    log_info "Start service: sudo systemctl start $SERVICE_NAME"
    log_info "Check status: sudo systemctl status $SERVICE_NAME"
    log_info "View logs: sudo journalctl -u $SERVICE_NAME -f"
}

# Test the setup
test_setup() {
    log_info "Testing the setup..."

    # Activate virtual environment
    source "$VENV_DIR/bin/activate"

    # Test scraper
    log_info "Testing scraper..."
    if $PYTHON_EXECUTABLE -c "from scraper import ApprenticeshipScraper; scraper = ApprenticeshipScraper(); print('Scraper test: OK')"; then
        log_success "Scraper test passed"
    else
        log_error "Scraper test failed"
        return 1
    fi

    # Test bot import
    log_info "Testing bot import..."
    if $PYTHON_EXECUTABLE -c "from telegram_bot import get_available_states; print('Bot test: OK')"; then
        log_success "Bot import test passed"
    else
        log_error "Bot import test failed"
        return 1
    fi

    # Test update scheduler
    log_info "Testing update scheduler..."
    if $PYTHON_EXECUTABLE -c "import update_scheduler; print('Scheduler test: OK')"; then
        log_success "Scheduler test passed"
    else
        log_error "Scheduler test failed"
        return 1
    fi

    log_success "All tests passed!"
}

# Create .env file if it doesn't exist
setup_env_file() {
    if [ ! -f ".env" ]; then
        log_info "Creating .env file template..."
        cat > .env << 'EOF'
# Telegram Bot Token (get from @BotFather)
BOT_TOKEN=your_telegram_bot_token_here

# NATS Session ID (PHPSESSID cookie from logged-in browser)
NATS_SESSION_ID=your_session_id_here
EOF
        log_warning "Please edit .env file with your actual bot token and NATS session ID"
    else
        log_info ".env file already exists"
    fi
}

# Main setup function
main() {
    log_info "Starting Apprenticeship Notification System setup..."
    log_info "Project directory: $PROJECT_DIR"

    check_os
    check_dependencies
    setup_env_file
    setup_python_env
    setup_cron_jobs
    setup_systemd_service
    test_setup

    log_success "Setup complete!"
    echo
    log_info "Next steps:"
    echo "1. Edit .env file with your bot token and NATS session ID"
    echo "2. Run initial data scrape: source $VENV_DIR/bin/activate && python scraper.py"
    echo "3. Start the bot service: sudo systemctl start nats-telegram-bot"
    echo "4. Monitor logs: sudo journalctl -u nats-telegram-bot -f"
    echo
    log_info "System will automatically update data daily at 2 AM via cron"
}

# Run main function
main "$@"
