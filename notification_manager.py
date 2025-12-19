import telebot
import sqlite3
import logging
import time
from datetime import datetime
from scraper import ApprenticeshipScraper

logger = logging.getLogger(__name__)

class NotificationManager:
    def __init__(self, bot_token, bot_users_db='bot_users.db'):
        self.bot = telebot.TeleBot(bot_token)
        self.bot_users_db = bot_users_db
        self.scraper = ApprenticeshipScraper()

    def get_users_for_state(self, state):
        """Get chat_ids of users registered for a specific state"""
        conn = sqlite3.connect(self.bot_users_db)
        cursor = conn.cursor()
        cursor.execute('SELECT chat_id FROM users WHERE UPPER(state_name) = ? AND registered = 1', (state.upper(),))
        results = cursor.fetchall()
        conn.close()
        return [row[0] for row in results]

    def send_new_apprenticeship_notification(self, chat_id, state, new_jobs):
        """Send notification about new jobs for user's state"""
        try:
            if not new_jobs:
                return False

            # Create notification message
            message = f"🆕 New Apprenticeships Available in {state}!\n\n"
            message += f"{len(new_jobs)} new opportunity(ies) found:\n\n"

            for i, (job_id, location, url, job_state) in enumerate(new_jobs[:5], 1):  # Limit to 5 per message
                message += f"{i}. {location}\n🔗 {url}\n\n"

            if len(new_jobs) > 5:
                message += f"... and {len(new_jobs) - 5} more! Use /select {state} to see all."

            # Send message
            self.bot.send_message(chat_id, message, disable_web_page_preview=True)

            # Mark notifications as sent
            for job_id, _, _, _ in new_jobs:
                self.scraper.mark_notification_sent(chat_id, job_id)

            logger.info(f"Sent notification to {chat_id} for {len(new_jobs)} new jobs in {state}")
            return True

        except Exception as e:
            logger.error(f"Failed to send notification to {chat_id}: {e}")
            return False

    def notify_users_about_state_updates(self, state, delay_between_notifications=1):
        """Notify all users registered for a state about new jobs"""
        users = self.get_users_for_state(state)

        if not users:
            logger.info(f"No users registered for {state}")
            return 0

        notified_count = 0

        for chat_id in users:
            # Get unsent jobs for this user
            unsent_jobs = self.scraper.get_unsent_apprenticeships_for_user(chat_id, state)

            if unsent_jobs:
                success = self.send_new_apprenticeship_notification(chat_id, state, unsent_jobs)
                if success:
                    notified_count += 1

                # Add delay to avoid hitting rate limits
                time.sleep(delay_between_notifications)

        logger.info(f"Notified {notified_count} users about new jobs in {state}")
        return notified_count

    def find_states_with_new_data(self):
        """Find states that have new apprenticeship data"""
        old_counts = self.scraper.get_old_state_counts()
        new_counts = self.scraper.get_state_counts()

        states_with_updates = []

        for state, new_count in new_counts.items():
            old_count = old_counts.get(state, 0)
            if new_count > old_count:
                states_with_updates.append((state, old_count, new_count))

        return states_with_updates

    def process_all_notifications(self):
        """Process notifications for all states with new data"""
        states_with_updates = self.find_states_with_new_data()
        total_notifications = 0

        for state, old_count, new_count in states_with_updates:
            logger.info(f"Processing notifications for {state}: {old_count} → {new_count} jobs")
            notified_count = self.notify_users_about_state_updates(state)
            total_notifications += notified_count

        return total_notifications

    def get_notification_stats(self):
        """Get notification statistics"""
        conn = sqlite3.connect(self.scraper.db_path)
        cursor = conn.cursor()

        # Total notifications sent
        cursor.execute('SELECT COUNT(*) FROM user_notifications')
        total_sent = cursor.fetchone()[0]

        # Notifications by state
        cursor.execute('''
            SELECT a.state, COUNT(*) as count
            FROM user_notifications n
            JOIN apprenticeships a ON n.apprenticeship_id = a.id
            GROUP BY a.state
            ORDER BY count DESC
        ''')
        state_stats = cursor.fetchall()

        # Recent notifications (last 24 hours)
        cursor.execute('''
            SELECT COUNT(*) FROM user_notifications
            WHERE sent_at > datetime('now', '-1 day')
        ''')
        recent = cursor.fetchone()[0]

        conn.close()

        return {
            'total_notifications': total_sent,
            'recent_notifications': recent,
            'notifications_by_state': dict(state_stats)
        }

if __name__ == '__main__':
    # Test the notification manager
    import os
    from dotenv import load_dotenv

    load_dotenv()
    BOT_TOKEN = os.getenv('BOT_TOKEN')

    if not BOT_TOKEN:
        print("BOT_TOKEN not found in .env")
        exit(1)

    manager = NotificationManager(BOT_TOKEN)

    # Test finding states with new data
    states_with_updates = manager.find_states_with_new_data()
    print(f"States with updates: {states_with_updates}")

    # Test notification stats
    stats = manager.get_notification_stats()
    print(f"Notification stats: {stats}")

    # Test getting users for a state
    if states_with_updates:
        test_state = states_with_updates[0][0]
        users = manager.get_users_for_state(test_state)
        print(f"Users for {test_state}: {len(users)} users")
