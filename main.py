#!/usr/bin/env python3
"""
Main entry point for the Apprenticeship Notification System

This file is kept minimal as the main functionality has been moved to:
- scraper.py: Data scraping and caching logic
- telegram_bot.py: Telegram bot functionality
- update_scheduler.py: Daily data update scheduler

To run the system:
1. Run scraper initially: python scraper.py
2. Start the bot: python telegram_bot.py
3. Schedule daily updates: python update_scheduler.py (or use cron/Task Scheduler)
"""

if __name__ == '__main__':
    print("Apprenticeship Notification System")
    print("===================================")
    print("Run the following commands:")
    print("1. python scraper.py          # Initial data scraping")
    print("2. python telegram_bot.py     # Start Telegram bot")
    print("3. python update_scheduler.py # Schedule daily updates")
