import sqlite3
import os

# --- New Path Logic ---
# Get the directory where *this file* (create_db.py) is located
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
# Go one level up to get the project root
PROJECT_ROOT = os.path.abspath(os.path.join(THIS_DIR, '..'))
DB_DIR = os.path.join(PROJECT_ROOT, 'db') # DB will be in the *root* folder
# --- End New Path Logic ---

DB_PATH = os.path.join(DB_DIR, 'detrust.db')

def create_database():
    os.makedirs(DB_DIR, exist_ok=True)
    print(f"Connecting to database at {DB_PATH}...")
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        print("Database connected. Creating tables...")
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS WalletScores (
            wallet_id TEXT PRIMARY KEY, wallet_score REAL NOT NULL,
            total_txns INTEGER, total_illicit INTEGER,
            illicit_rate REAL, last_updated TEXT NOT NULL
        )
        ''')
        print("Created 'WalletScores' table.")
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS TransactionRisk (
            tx_id TEXT PRIMARY KEY, wallet_id TEXT NOT NULL,
            risk_class INTEGER NOT NULL, risk_probability REAL,
            block_time TEXT,
            FOREIGN KEY (wallet_id) REFERENCES WalletScores (wallet_id)
        )
        ''')
        print("Created 'TransactionRisk' table.")
        conn.commit()
        conn.close()
        print(f"Successfully set up database at {DB_PATH}")
    except sqlite3.Error as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    create_database()