import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import PowerTransformer # <-- UPGRADE 1
from sklearn.metrics import mean_squared_error, r2_score
from lightgbm import LGBMRegressor # <-- UPGRADE 2
import numpy as np
import os
import sys

print("--- Starting Model 2: Wallet Score (V5 - Production Grade) ---")

# --- 1. Configuration ---
DATA_PATH = '../data/dataset_with_balanced_wallets.csv' 
MODEL_DIR = 'saved_models'
MODEL_PATH = os.path.join(MODEL_DIR, 'btc_wallet_score_model.pkl')
SCALER_PATH = os.path.join(MODEL_DIR, 'btc_wallet_score_scaler.pkl')

FEATURES = ['total_txns', 'total_illicit', 'illicit_rate']
TARGET = 'wallet_score' 

# --- 2. Load and Preprocess Data ---
print(f"Loading data from {DATA_PATH}...")
try:
    df = pd.read_csv(DATA_PATH)
except FileNotFoundError:
    print(f"Error: Data file not found at {DATA_PATH}")
    sys.exit(1)

print("Data loaded. Preprocessing for Model 2...")

# Handle potential typos
df.rename(columns={'wallet_scor': 'wallet_score'}, inplace=True)

df_wallets = df.drop_duplicates(subset=['wallet_id'])
df_clean = df_wallets[FEATURES + [TARGET]].dropna()
X = df_clean[FEATURES]
y = df_clean[TARGET]

# --- 3. DATA DIAGNOSTICS (CRITICAL!) ---
print("\n--- DATA DIAGNOSTICS (Model 2) ---")
print("Target Score Statistics (Raw):")
print(y.describe())
print("\nFeature Statistics (Raw):")
print(X.describe())
print("--------------------------------------\n")
# --- END DIAGNOSTICS ---

if len(X) < 100:
    print("Error: Not enough data to train. Need at least 100 rows.")
    sys.exit(1)

# --- 4. Scale Features ---
scaler = PowerTransformer(method='yeo-johnson')
X_scaled = scaler.fit_transform(X)
print("Data scaling complete using PowerTransformer.")

# --- 5. Train Model ---
print("Splitting data and training LGBMRegressor...")
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)

# LGBMRegressor is a powerful, modern regression model
model = LGBMRegressor(
    random_state=42, 
    n_jobs=-1
)
model.fit(X_train, y_train)

# --- 6. Evaluate Model ---
print("\n--- Model 2 (LGBM) Evaluation ---")
y_pred = model.predict(X_test)
rmse = np.sqrt(mean_squared_error(y_test, y_pred))
r2 = r2_score(y_test, y_pred)
print(f"Root Mean Squared Error (RMSE): {rmse:.4f}")
print(f"R-squared (R2 Score): {r2:.4f} (Closer to 1.0 is better)")

# --- 7. Save Model ---
os.makedirs(MODEL_DIR, exist_ok=True)
print(f"Saving model to {MODEL_PATH}")
joblib.dump(model, MODEL_PATH)
print(f"Saving scaler to {SCALER_PATH}")
joblib.dump(scaler, SCALER_PATH)
print("--- Wallet Score Model (V5) training complete. ---")
