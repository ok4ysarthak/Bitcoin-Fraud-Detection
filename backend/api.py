import os
import sys
from flask import Flask, jsonify, request
from flask_cors import CORS
import math

# Add the project root to the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
try:
    from database import db_handler 
except ImportError:
    print("Error: Could not import db_handler.")
    exit()

# Initialize Flask App
app = Flask(__name__)
CORS(app) 
print("Starting API server...")

@app.route('/')
def home():
    return "DeTrust Bitcoin Oracle API is running."

# --- ENDPOINT FOR WALLET SEARCH ---
@app.route('/get_score/<wallet_id>', methods=['GET'])
def get_score(wallet_id):
    print(f"[API] Received request for wallet score: {wallet_id}")
    try:
        wallet_data = db_handler.get_wallet(wallet_id)
        if wallet_data:
            return jsonify({"found": True, **wallet_data}), 200
        else:
            return jsonify({"found": False, "message": "Wallet not scored yet."}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- ENDPOINT FOR TX SEARCH ---
@app.route('/get_tx_risk/<tx_id>', methods=['GET'])
def get_tx_risk(tx_id):
    print(f"[API] Received request for tx_id: {tx_id}")
    try:
        tx_data = db_handler.get_transaction_by_id(tx_id)
        if tx_data:
            return jsonify({"found": True, **tx_data}), 200
        else:
            return jsonify({"found": False, "message": "Transaction not scored yet."}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- ENDPOINT FOR LIVE FEED ---
@app.route('/get_latest_transactions', methods=['GET'])
def get_latest_transactions():
    limit = request.args.get('limit', default=10, type=int)
    print(f"[API] Received request for {limit} latest transactions (enriched).")
    try:
        transactions = db_handler.get_globally_recent_transactions(limit)
        enriched_results = []
        for tx in transactions:
            wallet_id = tx['wallet_id']
            wallet_data = db_handler.get_wallet(wallet_id)
            wallet_score_1_to_10 = "N/A"
            if wallet_data:
                wallet_score_1_to_10 = round(wallet_data['wallet_score'] / 10.0, 1)
            
            tx['wallet_score'] = wallet_score_1_to_10
            enriched_results.append(tx)
        return jsonify(enriched_results), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- NEW: ENDPOINT FOR ALL WALLETS (PAGINATED) ---
@app.route('/get_all_wallets', methods=['GET'])
def get_all_wallets():
    page = request.args.get('page', default=1, type=int)
    per_page = 20
    try:
        wallets = db_handler.get_all_wallets(page, per_page)
        total_wallets = db_handler.get_wallet_count()
        total_pages = math.ceil(total_wallets / per_page)
        
        return jsonify({
            "wallets": wallets,
            "page": page,
            "per_page": per_page,
            "total_wallets": total_wallets,
            "total_pages": total_pages
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- NEW: ENDPOINT FOR ALL TRANSACTIONS (PAGINATED) ---
@app.route('/get_all_transactions', methods=['GET'])
def get_all_transactions():
    page = request.args.get('page', default=1, type=int)
    per_page = 20
    try:
        transactions = db_handler.get_all_transactions(page, per_page)
        total_txs = db_handler.get_transaction_count()
        total_pages = math.ceil(total_txs / per_page)

        return jsonify({
            "transactions": transactions,
            "page": page,
            "per_page": per_page,
            "total_transactions": total_txs,
            "total_pages": total_pages
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    if not os.path.exists(db_handler.DB_PATH):
        print(f"Database not found at {db_handler.DB_PATH}")
    else:
        app.run(host='0.0.0.0', port=5000, debug=True)