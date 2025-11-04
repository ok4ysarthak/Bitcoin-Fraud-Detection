import sqlite3
import os
from datetime import datetime

# --- New Path Logic ---
# Get the directory where *this file* (db_handler.py) is located
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
# Go one level up to get the project root
PROJECT_ROOT = os.path.abspath(os.path.join(THIS_DIR, '..'))
DB_DIR = os.path.join(PROJECT_ROOT, 'db') # DB is in the *root* folder
DB_PATH = os.path.join(DB_DIR, 'detrust.db')
# --- End New Path Logic ---

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ... (rest of the file remains the same) ...

def get_recent_transactions(wallet_id, limit=5):
    """
    Retrieves the most recent transactions for a given wallet_id.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT tx_id, risk_class, risk_probability, block_time
        FROM TransactionRisk
        WHERE wallet_id = ?
        ORDER BY block_time DESC
        LIMIT ?
        ''', (wallet_id, limit))
        
        transactions = cursor.fetchall()
        conn.close()
        
        return transactions # Returns a list of sqlite3.Row objects
            
    except sqlite3.Error as e:
        print(f"DB Error getting recent transactions for {wallet_id}: {e}")
        return []

# ... (all your other functions like get_db_connection, get_wallet, etc.) ...

def get_transaction_by_id(tx_id):
    """
    Retrieves a single transaction's risk data by its tx_id.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM TransactionRisk WHERE tx_id = ?", (tx_id,))
        tx_data = cursor.fetchone()
        
        conn.close()
        
        if tx_data:
            return dict(tx_data) # Return as a simple dictionary
        else:
            return None # Transaction not found
            
    except sqlite3.Error as e:
        print(f"DB Error getting transaction {tx_id}: {e}")
        return None

def get_globally_recent_transactions(limit=10):
    """
    Retrieves the most recent transactions processed by the oracle, globally.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT tx_id, wallet_id, risk_class, risk_probability, block_time
        FROM TransactionRisk
        ORDER BY block_time DESC
        LIMIT ?
        ''', (limit,))
        
        transactions = cursor.fetchall()
        conn.close()
        
        return [dict(tx) for tx in transactions] # Return a list of dictionaries
            
    except sqlite3.Error as e:
        print(f"DB Error getting recent global transactions: {e}")
        return []

def get_wallet(wallet_id):
    """
    Retrieves a single wallet's data from the database.
    This will be used by the oracle to get the "current" state
    before calculating a new score.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM WalletScores WHERE wallet_id = ?", (wallet_id,))
        wallet_data = cursor.fetchone()
        
        conn.close()
        
        if wallet_data:
            return dict(wallet_data) # Return as a simple dictionary
        else:
            return None # Wallet is not in our database yet
            
    except sqlite3.Error as e:
        print(f"DB Error getting wallet {wallet_id}: {e}")
        return None

def update_wallet_score(wallet_id, score, total_txns, total_illicit, illicit_rate):
    """
    Inserts a new wallet or updates an existing one.
    This is the main function our oracle will call.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        now = datetime.utcnow().isoformat()
        
        # This is an "UPSERT" command:
        # It tries to INSERT. If the wallet_id already exists (PRIMARY KEY constraint),
        # it will run the UPDATE command instead.
        cursor.execute('''
        INSERT INTO WalletScores (
            wallet_id, wallet_score, total_txns, 
            total_illicit, illicit_rate, last_updated
        ) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(wallet_id) DO UPDATE SET
            wallet_score = excluded.wallet_score,
            total_txns = excluded.total_txns,
            total_illicit = excluded.total_illicit,
            illicit_rate = excluded.illicit_rate,
            last_updated = excluded.last_updated
        ''', (wallet_id, score, total_txns, total_illicit, illicit_rate, now))
        
        conn.commit()
        conn.close()
        
        print(f"[DB] Successfully updated wallet: {wallet_id} | Score: {score:.2f}")
        return True
        
    except sqlite3.Error as e:
        print(f"DB Error updating wallet {wallet_id}: {e}")
        return False

def add_transaction_risk(tx_id, wallet_id, risk_class, risk_probability, block_time):
    """
    Logs a single transaction's risk score to the database.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # We use "INSERT OR IGNORE" so if we accidentally
        # process the same transaction twice, it won't crash.
        cursor.execute('''
        INSERT OR IGNORE INTO TransactionRisk (
            tx_id, wallet_id, risk_class, risk_probability, block_time
        ) VALUES (?, ?, ?, ?, ?)
        ''', (tx_id, wallet_id, risk_class, risk_probability, block_time))
        
        conn.commit()
        conn.close()
        
        print(f"[DB] Successfully logged transaction: {tx_id}")
        return True

    except sqlite3.Error as e:
        print(f"DB Error adding tx {tx_id}: {e}")
        return False

# --- You can run this file directly to test the handler ---
if __name__ == "__main__":
    print("Testing database handler...")
    
    # Ensure the DB exists first
    if not os.path.exists(DB_PATH):
        print("Database file not found. Running create_db.py...")
        from create_db import create_database
        create_database()
    
    # Test updating a wallet
    test_wallet = "test_wallet_123"
    update_wallet_score(test_wallet, 95.5, 10, 1, 0.10)
    
    # Test retrieving the wallet
    wallet_data = get_wallet(test_wallet)
    print("\nRetrieved wallet data:")
    print(wallet_data)
    
    if wallet_data and wallet_data['wallet_score'] == 95.5:
        print("\n✅ Database handler test successful!")
    else:
        print("\n❌ Database handler test failed.")

# ... (all your other functions remain the same) ...

def get_wallet_count():
    """Counts the total number of wallets in the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM WalletScores")
        count = cursor.fetchone()[0]
        conn.close()
        return count
    except sqlite3.Error as e:
        print(f"DB Error counting wallets: {e}")
        return 0

def get_all_wallets(page=1, per_page=20):
    """Retrieves a paginated list of all wallets."""
    offset = (page - 1) * per_page
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM WalletScores
            ORDER BY last_updated DESC
            LIMIT ? OFFSET ?
        ''', (per_page, offset))
        wallets = cursor.fetchall()
        conn.close()
        return [dict(w) for w in wallets]
    except sqlite3.Error as e:
        print(f"DB Error getting all wallets: {e}")
        return []

def get_transaction_count():
    """Counts the total number of transactions in the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM TransactionRisk")
        count = cursor.fetchone()[0]
        conn.close()
        return count
    except sqlite3.Error as e:
        print(f"DB Error counting transactions: {e}")
        return 0

def get_all_transactions(page=1, per_page=20):
    """Retrieves a paginated list of all transactions."""
    offset = (page - 1) * per_page
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM TransactionRisk
            ORDER BY block_time DESC
            LIMIT ? OFFSET ?
        ''', (per_page, offset))
        transactions = cursor.fetchall()
        conn.close()
        return [dict(tx) for tx in transactions]
    except sqlite3.Error as e:
        print(f"DB Error getting all transactions: {e}")
        return []