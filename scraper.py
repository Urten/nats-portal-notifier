import requests
import re
import sqlite3
from datetime import datetime, timedelta
import logging
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ApprenticeshipScraper:
    def __init__(self, db_path='apprenticeships.db'):
        self.db_path = db_path
        self.session = requests.Session()
        self._setup_session()
        self._init_db()

    def _setup_session(self):
        """Set up the requests session with headers and cookies"""
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Referer": "https://nats.education.gov.in/student_login.php",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
            "Priority": "u=0, i",
        })
        session_id = os.getenv('NATS_SESSION_ID', '49la988bn4phgud809k3suv0ch')
        self.session.cookies.update({
            "PHPSESSID": session_id
        })

    def _init_db(self):
        """Initialize the database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create apprenticeships table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS apprenticeships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                url TEXT NOT NULL,
                state TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create cache metadata table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cache_metadata (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create data versions table for tracking state counts
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS data_versions (
                state TEXT PRIMARY KEY,
                last_count INTEGER NOT NULL DEFAULT 0,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create user notifications table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                apprenticeship_id INTEGER NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(chat_id, apprenticeship_id)
            )
        ''')

        conn.commit()
        conn.close()

    def _get_cache_timestamp(self):
        """Get the last cache update timestamp"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM cache_metadata WHERE key = ?', ('last_updated',))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None

    def _set_cache_timestamp(self):
        """Update the cache timestamp"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO cache_metadata (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        ''', ('last_updated', datetime.now().isoformat()))
        conn.commit()
        conn.close()

    def is_cache_valid(self, max_age_hours=24):
        """Check if cached data is still valid"""
        timestamp_str = self._get_cache_timestamp()
        if not timestamp_str:
            return False

        try:
            last_updated = datetime.fromisoformat(timestamp_str)
            age = datetime.now() - last_updated
            return age < timedelta(hours=max_age_hours)
        except (ValueError, TypeError):
            return False

    def _clear_old_data(self):
        """Clear existing apprenticeship data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM apprenticeships')
        conn.commit()
        conn.close()

    def _save_to_db(self, apprenticeships):
        """Save apprenticeship data to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for location, url in apprenticeships:
            state = location.split('-')[0] if '-' in location else 'UNKNOWN'
            cursor.execute('''
                INSERT INTO apprenticeships (location, url, state)
                VALUES (?, ?, ?)
            ''', (location, url, state))

        conn.commit()
        conn.close()

    def scrape_href_list(self):
        """Scrape the dashboard to get href list"""
        logger.info("Scraping dashboard for href list...")
        try:
            dashboard_url = "https://nats.education.gov.in/student_module/student-dashboard.php"
            response = self.session.get(dashboard_url)
            response.raise_for_status()

            # Parse href attributes
            href_list = re.findall(r'href="(view_apprenticeship\.php\?id=\d+)"', response.text)
            logger.info(f"Found {len(href_list)} apprenticeship links")
            return href_list

        except Exception as e:
            logger.error(f"Error scraping href list: {e}")
            return []

    def scrape_location_details(self, href_list):
        """Scrape location details for each href"""
        logger.info(f"Scraping location details for {len(href_list)} apprenticeships...")
        base_url = "https://nats.education.gov.in/student_module/"
        apprenticeships = []

        for i, href in enumerate(href_list, 1):
            full_url = base_url + href
            try:
                response = self.session.get(full_url)
                response.raise_for_status()

                # Extract selected options and find location
                selected_options = re.findall(r'<option[^>]*selected[^>]*>([^<]+)</option>', response.text, re.IGNORECASE)
                location = None

                for option in selected_options:
                    option_text = option.strip()
                    # Look for location format (STATE-CITY-PINCODE)
                    if '-' in option_text and len(option_text.split('-')) >= 3:
                        parts = option_text.split('-')
                        if len(parts) >= 3 and parts[-1].isdigit() and len(parts[-1]) == 6:
                            location = option_text
                            break

                if location:
                    apprenticeships.append((location, full_url))
                    logger.info(f"[{i}/{len(href_list)}] Processed: {location}")
                else:
                    logger.warning(f"[{i}/{len(href_list)}] No location found for {href}")

            except Exception as e:
                logger.error(f"[{i}/{len(href_list)}] Error fetching {href}: {e}")

        logger.info(f"Successfully scraped {len(apprenticeships)} apprenticeship locations")
        return apprenticeships

    def scrape_and_cache(self):
        """Main method to scrape data and cache it"""
        logger.info("Starting data scraping and caching...")

        # Scrape data
        href_list = self.scrape_href_list()
        if not href_list:
            logger.error("No href list found, aborting")
            return False

        apprenticeships = self.scrape_location_details(href_list)
        if not apprenticeships:
            logger.error("No apprenticeship data found, aborting")
            return False

        # Cache data
        self._clear_old_data()
        self._save_to_db(apprenticeships)
        self._set_cache_timestamp()

        logger.info(f"Successfully cached {len(apprenticeships)} apprenticeships")
        return True

    def get_cached_apprenticeships(self):
        """Get all cached apprenticeships"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT location, url, state FROM apprenticeships ORDER BY location')
        results = cursor.fetchall()
        conn.close()
        return results

    def get_apprenticeships_by_state(self, state):
        """Get apprenticeships filtered by state"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT location, url FROM apprenticeships WHERE UPPER(state) = ? ORDER BY location', (state.upper(),))
        results = cursor.fetchall()
        conn.close()
        return results

    def get_available_states(self):
        """Get list of unique states from cached data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT DISTINCT state FROM apprenticeships ORDER BY state')
        results = cursor.fetchall()
        conn.close()
        return [row[0] for row in results]

    def get_state_counts(self):
        """Get current apprenticeship counts per state"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT state, COUNT(*) as count FROM apprenticeships GROUP BY state')
        results = cursor.fetchall()
        conn.close()
        return {row[0]: row[1] for row in results}

    def update_state_counts(self):
        """Update the data_versions table with current counts"""
        state_counts = self.get_state_counts()
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for state, count in state_counts.items():
            cursor.execute('''
                INSERT OR REPLACE INTO data_versions (state, last_count, last_updated)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            ''', (state, count))

        conn.commit()
        conn.close()

    def get_old_state_counts(self):
        """Get previously recorded state counts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT state, last_count FROM data_versions')
        results = cursor.fetchall()
        conn.close()
        return {row[0]: row[1] for row in results}

    def get_new_apprenticeships_since_update(self):
        """Get apprenticeships added since the last state count update"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get the most recent update timestamp from data_versions
        cursor.execute('SELECT MAX(last_updated) FROM data_versions')
        result = cursor.fetchone()
        last_update = result[0] if result and result[0] else None

        if not last_update:
            # If no previous update, return empty
            conn.close()
            return []

        # Get apprenticeships created after the last update
        cursor.execute('''
            SELECT id, location, url, state, created_at
            FROM apprenticeships
            WHERE created_at > ?
            ORDER BY created_at DESC
        ''', (last_update,))

        results = cursor.fetchall()
        conn.close()
        return results

    def get_users_for_state(self, state):
        """Get chat_ids of users registered for a specific state"""
        # This method will be in the NotificationManager since it needs access to bot_users.db
        pass

    def mark_notification_sent(self, chat_id, apprenticeship_id):
        """Mark that a notification has been sent to a user for a specific apprenticeship"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO user_notifications (chat_id, apprenticeship_id)
                VALUES (?, ?)
            ''', (chat_id, apprenticeship_id))
            conn.commit()
        except sqlite3.IntegrityError:
            # Notification already exists, skip
            pass
        conn.close()

    def get_unsent_apprenticeships_for_user(self, chat_id, state):
        """Get apprenticeships that haven't been notified to a specific user"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT a.id, a.location, a.url, a.state
            FROM apprenticeships a
            LEFT JOIN user_notifications n ON a.id = n.apprenticeship_id AND n.chat_id = ?
            WHERE a.state = ? AND n.id IS NULL
            ORDER BY a.created_at DESC
        ''', (chat_id, state))

        results = cursor.fetchall()
        conn.close()
        return results

    def get_cache_stats(self):
        """Get cache statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Total apprenticeships
        cursor.execute('SELECT COUNT(*) FROM apprenticeships')
        total = cursor.fetchone()[0]

        # States count
        cursor.execute('SELECT COUNT(DISTINCT state) FROM apprenticeships')
        states = cursor.fetchone()[0]

        # Last updated
        cursor.execute('SELECT value FROM cache_metadata WHERE key = ?', ('last_updated',))
        last_updated = cursor.fetchone()
        last_updated = last_updated[0] if last_updated else None

        conn.close()

        return {
            'total_apprenticeships': total,
            'total_states': states,
            'last_updated': last_updated
        }

if __name__ == '__main__':
    # Test the scraper
    scraper = ApprenticeshipScraper()
    print("Cache stats:", scraper.get_cache_stats())

    if not scraper.is_cache_valid():
        print("Cache is invalid, scraping new data...")
        success = scraper.scrape_and_cache()
        print("Scraping successful:", success)
    else:
        print("Cache is valid, using existing data")

    print("Available states:", scraper.get_available_states())
    print("Sample apprenticeships for GUJARAT:", scraper.get_apprenticeships_by_state('GUJARAT')[:3])
