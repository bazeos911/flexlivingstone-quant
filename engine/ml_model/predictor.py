import joblib
import pandas as pd
import logging
import os

log = logging.getLogger("ml_predictor")

# Load the model once when the bot starts
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xgboost_btc_model.pkl")
try:
    model = joblib.load(MODEL_PATH)
    log.info("🧠 XGBoost Model loaded successfully!")
except Exception as e:
    model = None
    log.error(f"❌ Failed to load XGBoost model: {e}")

def get_ml_probability(df):
    """
    Takes the latest DataFrame (with rsi, ema9, ema21, atr, candle_size)
    and asks the model for the probability of the next candle going UP.
    """
    if model is None:
        return 0.5 # Neutral if model failed to load
        
    try:
        # Get the very last row of data
        latest = df.iloc[-1]
        
        # Create a dataframe with the exact feature names used in training
        features = pd.DataFrame([{
            'close': latest['closePrice'],
            'volume': latest['lastTradedVolume'],
            'rsi': latest['rsi'],
            'ema9': latest['ema9'],
            'ema21': latest['ema21'],
            'atr': latest['atr'],
            'candle_size': latest['candle_size']
        }])
        
        # Predict probability (returns array like [[prob_down, prob_up]])
        prob_up = model.predict_proba(features)[0][1]
        return prob_up
    except Exception as e:
        log.error(f"❌ ML Prediction Error: {e}")
        return 0.5
