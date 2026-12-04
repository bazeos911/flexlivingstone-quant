import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib
import time

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_atr(df, period=14):
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    return true_range.rolling(window=period).mean()

def train_xgboost():
    print("🧠 Loading 10 years of BTC data...")
    df = pd.read_csv("btc_15m_10years.csv")
    
    print("🔧 Engineering features (Indicators)...")
    # Calculate Indicators
    df['rsi'] = calculate_rsi(df['close'])
    df['ema9'] = df['close'].ewm(span=9, adjust=False).mean()
    df['ema21'] = df['close'].ewm(span=21, adjust=False).mean()
    df['atr'] = calculate_atr(df)
    
    # Calculate candle size (High - Low)
    df['candle_size'] = df['high'] - df['low']
    
    # We want to predict if the NEXT candle will close HIGHER than the current close
    # 1 = UP, 0 = DOWN
    df['target'] = (df['close'].shift(-1) > df['close']).astype(int)
    
    # Drop rows with NaN values (caused by rolling windows)
    df = df.dropna()
    
    print(f"📊 Dataset ready. Total rows: {len(df)}")
    
    # Define Features (X) and Target (y)
    features = ['close', 'volume', 'rsi', 'ema9', 'ema21', 'atr', 'candle_size']
    X = df[features]
    y = df['target']
    
    # Split into Training (80%) and Testing (20%) 
    # shuffle=False is CRUCIAL for time-series data to prevent look-ahead bias
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
    
    print("🚀 Training XGBoost Model (This might take 1-2 minutes)...")
    start_time = time.time()
    
    # Initialize XGBoost Classifier
    model = xgb.XGBClassifier(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=5,
        random_state=42,
        n_jobs=-1 # Use all CPU cores on your VPS
    )
    
    # Train the model
    model.fit(X_train, y_train)
    
    print(f"✅ Training complete in {time.time() - start_time:.2f} seconds!")
    
    # Evaluate the model
    print("📈 Evaluating model on unseen test data...")
    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)
    print(f"🎯 Model Accuracy: {accuracy * 100:.2f}%")
    print("\nClassification Report:")
    print(classification_report(y_test, predictions))
    
    # Save the model to disk
    model_filename = "xgboost_btc_15m_model.json"
    model.get_booster().save_model(model_filename)
    print(f"💾 Model saved as {model_filename}")

if __name__ == "__main__":
    train_xgboost()
