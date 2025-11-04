import os
import time
import requests
import joblib
import pandas as pd
import numpy as np
from datetime import datetime

# Import our database handler from Phase 2
# We need to add the parent directory to the path to find the 'database' module
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
try:
    from database import db_handler
except ImportError:
    print("Error: Could not import db_handler. Make sure db_handler.py is in the 'database' folder.")
    exit()

# --- 1. Configuration ---
print("Starting Oracle...")

# API Endpoints
LATEST_HASH_URL = "https://blockchain.info/q/latesthash"
BLOCK_URL = "https://blockchain.info/rawblock/{}"

# Paths to Models
MODEL_DIR = '../ml_models/saved_models'
TX_RISK_MODEL_PATH = os.path.join(MODEL_DIR, 'btc_tx_risk_model.pkl')
TX_RISK_SCALER_PATH = os.path.join(MODEL_DIR, 'btc_tx_risk_scaler.pkl')
WALLET_SCORE_MODEL_PATH = os.path.join(MODEL_DIR, 'btc_wallet_score_model.pkl')
WALLET_SCORE_SCALER_PATH = os.path.join(MODEL_DIR, 'btc_wallet_score_scaler.pkl')

# State file (to remember the last block we processed)
LAST_BLOCK_FILE = 'last_processed_block.txt'

# --- 2. Load ML Models ---
print("Loading ML models...")
try:
    tx_risk_model = joblib.load(TX_RISK_MODEL_PATH)
    tx_risk_scaler = joblib.load(TX_RISK_SCALER_PATH)
    wallet_score_model = joblib.load(WALLET_SCORE_MODEL_PATH)
    wallet_score_scaler = joblib.load(WALLET_SCORE_SCALER_PATH)
    print("✅ Models loaded successfully.")
except FileNotFoundError:
    print("Error: Model files not found. Make sure you have run Phase 1 training.")
    exit()
except Exception as e:
    print(f"Error loading models: {e}")
    exit()

# --- 3. Helper Functions ---

def get_last_processed_block():
    """Reads the hash of the last block we processed."""
    try:
        with open(LAST_BLOCK_FILE, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return None # No file, so we'll start fresh

def set_last_processed_block(block_hash):
    """Saves the hash of the last block we processed."""
    with open(LAST_BLOCK_FILE, 'w') as f:
        f.write(block_hash)

def get_json_from_api(url):
    """Handles API requests and returns JSON."""
    try:
        response = requests.get(url)
        response.raise_for_status() # Raises an error for bad responses (4xx, 5xx)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"API Error: {e}")
        return None

# --- 4. Core Oracle Logic ---

def process_transaction(tx):
    """
    Processes a single Bitcoin transaction using the DECOUPLED model flow.
    (V5.1 - Fixes feature name warnings)
    """
    try:
        # --- A. Extract Base Features ---
        tx_id = tx['hash']
        
        in_txs_degree = len(tx['inputs'])
        out_txs_degree = len(tx['out'])
        
        total_satoshi = sum(output.get('value', 0) for output in tx['out'])
        total_BTC = total_satoshi / 100_000_000.0
        
        if not tx['inputs'][0].get('prev_out') or not tx['inputs'][0]['prev_out'].get('addr'):
            return  # Skip Coinbase (miner) transactions
        wallet_id = tx['inputs'][0]['prev_out']['addr']

        # --- B. Run Model 1 (Risk Score) ---
        model_1_features_df = pd.DataFrame(
            [[in_txs_degree, out_txs_degree, total_BTC]],
            columns=['in_txs_degree', 'out_txs_degree', 'total_BTC']
        )
        
        # --- FIX FOR USERWARNING ---
        # 1. Scale the data (this returns a numpy array)
        model_1_features_scaled_array = tx_risk_scaler.transform(model_1_features_df)
        
        # 2. Convert it back to a DataFrame with the correct feature names
        model_1_features_scaled_df = pd.DataFrame(
            model_1_features_scaled_array, 
            columns=['in_txs_degree', 'out_txs_degree', 'total_BTC']
        )
        # --- END FIX ---
        
        # 3. Predict using the scaled DataFrame
        predicted_class = int(tx_risk_model.predict(model_1_features_scaled_df)[0])
        all_probabilities = tx_risk_model.predict_proba(model_1_features_scaled_df)[0]
        risk_probability = float(np.max(all_probabilities))
        
        print(f"  [TX: {tx_id[:10]}...] Predicted Class: {predicted_class} (Prob: {risk_probability:.2f})")
        
        is_illicit_tx = 1 if predicted_class > 0 else 0
        
        block_time_iso = datetime.utcfromtimestamp(tx['time']).isoformat()
        db_handler.add_transaction_risk(tx_id, wallet_id, predicted_class, risk_probability, block_time_iso)

        # --- C. Get Wallet's CURRENT History ---
        current_wallet_data = db_handler.get_wallet(wallet_id)
        
        if current_wallet_data:
            current_total_txns = current_wallet_data['total_txns']
            current_total_illicit = current_wallet_data['total_illicit']
        else:
            current_total_txns = 0
            current_total_illicit = 0

        # --- D. Calculate NEW History ---
        new_total_txns = current_total_txns + 1
        new_total_illicit = current_total_illicit + is_illicit_tx
        new_illicit_rate = new_total_illicit / new_total_txns

        # --- E. Run Model 2 (Wallet Score) ---
        model_2_features_df = pd.DataFrame(
            [[new_total_txns, new_total_illicit, new_illicit_rate]],
            columns=['total_txns', 'total_illicit', 'illicit_rate']
        )
        
        # --- FIX FOR USERWARNING (Model 2) ---
        model_2_features_scaled_array = wallet_score_scaler.transform(model_2_features_df)
        
        model_2_features_scaled_df = pd.DataFrame(
            model_2_features_scaled_array,
            columns=['total_txns', 'total_illicit', 'illicit_rate']
        )
        # --- END FIX ---
        
        new_wallet_score = float(wallet_score_model.predict(model_2_features_scaled_df)[0])
        
        # --- F. Save to Database ---
        db_handler.update_wallet_score(
            wallet_id, new_wallet_score, new_total_txns,
            new_total_illicit, new_illicit_rate
        )

    except Exception as e:
        print(f"Error processing transaction {tx.get('hash', 'N/A')}: {e}")

def main_loop():
    """
    The main oracle loop. Runs as a batch job.
    """
    print("\n--- Oracle Loop Started ---")
    
    # 1. Get the latest block hash from the network
    print("Fetching latest block hash...")
    latest_hash = requests.get(LATEST_HASH_URL).text.strip()
    
    # 2. Get the last block we processed
    last_processed_hash = get_last_processed_block()
    
    # 3. Check if we've already done this block
    if latest_hash == last_processed_hash:
        print(f"No new blocks found. Latest is {latest_hash[:10]}...")
        return # Nothing to do

    print(f"New block found: {latest_hash}")
    
    # 4. Get the full block data
    block_data = get_json_from_api(BLOCK_URL.format(latest_hash))
    
    if not block_data:
        print("Failed to fetch block data, will try again next loop.")
        return

    transactions = block_data.get('tx', [])
    print(f"Processing {len(transactions)} transactions from block...")
    
    # 5. Process each transaction in the block
    for tx in transactions:
        process_transaction(tx)
        
    # 6. Save our progress
    set_last_processed_block(latest_hash)
    print(f"--- Finished processing block {latest_hash} ---")

# --- 5. Run the Oracle ---
if __name__ == "__main__":
    while True:
        try:
            main_loop()
            # This is how we make it a "batch schedule"
            # It will run, then sleep for 10 minutes (600 seconds)
            print("\nSleeping for 1 minute...")
            time.sleep(60)
        except KeyboardInterrupt:
            print("\nOracle stopped by user.")
            break
        except Exception as e:
            print(f"A critical error occurred: {e}")
            print("Restarting loop in 60 seconds...")
            time.sleep(60)