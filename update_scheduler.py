#!/usr/bin/env python3
"""
Apprenticeship Data Update Scheduler

This script updates the apprenticeship data every 24 hours.
Can be scheduled to run daily using cron (Linux/Mac) or Task Scheduler (Windows).

Usage:
- Linux/Mac: Add to crontab: 0 2 * * * /path/to/python /path/to/update_scheduler.py
- Windows: Use Task Scheduler to run daily at desired time
- Manual: python update_scheduler.py
"""

import sys
import os
from datetime import datetime
import logging

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scraper import ApprenticeshipScraper
from notification_manager import NotificationManager
import os
from dotenv import load_dotenv

# Set up logging to file
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('update_scheduler.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def update_apprenticeship_data():
    """Update apprenticeship data"""
    logger.info("Starting scheduled apprenticeship data update...")

    try:
        # Initialize scraper
        scraper = ApprenticeshipScraper()

        # Get current cache stats
        stats_before = scraper.get_cache_stats()
        logger.info(f"Cache stats before update: {stats_before}")

        # Check if cache needs updating
        if scraper.is_cache_valid():
            logger.info("Cache is still valid, skipping update")
            return True

        # Update data
        logger.info("Cache is outdated, scraping new data...")
        success = scraper.scrape_and_cache()

        if success:
            # Update state counts for notification tracking
            scraper.update_state_counts()

            # Get updated cache stats
            stats_after = scraper.get_cache_stats()
            logger.info(f"Update successful! Cache stats after update: {stats_after}")

            # Log the difference
            apprenticeships_diff = stats_after['total_apprenticeships'] - stats_before['total_apprenticeships']
            states_diff = stats_after['total_states'] - stats_before['total_states']

            logger.info(f"Apprenticeships change: {apprenticeships_diff:+d}")
            logger.info(f"States change: {states_diff:+d}")

            # Process notifications for new data
            if apprenticeships_diff > 0:
                logger.info("Processing notifications for new apprenticeship data...")

                # Load environment variables for bot token
                load_dotenv()
                bot_token = os.getenv('BOT_TOKEN')

                if bot_token:
                    try:
                        notification_manager = NotificationManager(bot_token)
                        notifications_sent = notification_manager.process_all_notifications()
                        logger.info(f"Sent {notifications_sent} notifications for new apprenticeships")
                    except Exception as e:
                        logger.error(f"Error processing notifications: {e}")
                else:
                    logger.warning("BOT_TOKEN not found, skipping notifications")
            else:
                logger.info("No new apprenticeships found, skipping notifications")

            return True
        else:
            logger.error("Update failed!")
            return False

    except Exception as e:
        logger.error(f"Error during update: {e}")
        return False

def main():
    """Main function"""
    logger.info("=" * 50)
    logger.info("Apprenticeship Data Update Scheduler Started")
    logger.info("=" * 50)

    start_time = datetime.now()
    success = update_apprenticeship_data()
    end_time = datetime.now()

    duration = end_time - start_time
    logger.info(f"Update completed in {duration.total_seconds():.2f} seconds")

    if success:
        logger.info("✅ Update completed successfully")
        sys.exit(0)
    else:
        logger.error("❌ Update failed")
        sys.exit(1)

if __name__ == '__main__':
    main()
