import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import PowerTransformer 
from sklearn.metrics import classification_report, accuracy_score
from lightgbm import LGBMClassifier
import os
import sys

print("--- Starting Model 1: Transaction Risk (V5.1 - Fixes) ---")

# --- 1. Configuration ---
DATA_PATH = '../data/dataset_with_balanced_wallets.csv' # RENAME this
MODEL_DIR = 'saved_models'
MODEL_PATH = os.path.join(MODEL_DIR, 'btc_tx_risk_model.pkl')
SCALER_PATH = os.path.join(MODEL_DIR, 'btc_tx_risk_scaler.pkl')

FEATURES = ['in_txs_degree', 'out_txs_degree', 'total_BTC']
TARGET = 'is_illicit'

# --- 2. Load and Preprocess Data ---
print(f"Loading data from {DATA_PATH}...")
try:
    df = pd.read_csv(DATA_PATH)
except FileNotFoundError:
    print(f"Error: Data file not found at {DATA_PATH}")
    sys.exit(1)

print("Data loaded. Preprocessing for Model 1...")
df_clean = df[FEATURES + [TARGET]].dropna()
X = df_clean[FEATURES]
y = df_clean[TARGET]

# --- 3. DATA DIAGNOSTICS ---
print("\n--- DATA DIAGNOSTICS (Model 1) ---")
print("Target Class Balance:")
print(y.value_counts(normalize=True))
print("\nFeature Statistics (Raw):")
print(X.describe())
print("--------------------------------------\n")

if len(X) < 100:
    print("Error: Not enough data to train.")
    sys.exit(1)
if len(y.unique()) < 2:
    print(f"Error: Target variable '{TARGET}' only has 1 class.")
    sys.exit(1)

# --- 4. Scale Features ---
scaler = PowerTransformer(method='yeo-johnson')
X_scaled = scaler.fit_transform(X)
print("Data scaling complete using PowerTransformer.")

# --- 5. Train Model ---
print("Splitting data and training LGBMClassifier...")
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42, stratify=y
)

# --- THIS IS THE FIX ---
model = LGBMClassifier(
    random_state=42, 
    n_jobs=-1, 
    is_unbalance=True # Corrected parameter (was 'is_unbalanced')
)
# --- END FIX ---

model.fit(X_train, y_train)

# --- 6. Evaluate Model ---
print("\n--- Model 1 (LGBM) Evaluation ---")
y_pred = model.predict(X_test)
print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
print("\nClassification Report:")
print(classification_report(y_test, y_pred))

# --- 7. Save Model ---
os.makedirs(MODEL_DIR, exist_ok=True)
print(f"Saving model to {MODEL_PATH}")
joblib.dump(model, MODEL_PATH)
print(f"Saving scaler to {SCALER_PATH}")
joblib.dump(scaler, SCALER_PATH)
print("--- Transaction Risk Model (V5.1) training complete. ---")