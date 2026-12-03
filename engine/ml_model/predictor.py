import xgboost as xgb
import pandas as pd
import logging
import os

log = logging.getLogger("ml_predictor")

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xgboost_btc_model.json")
try:
    # Load the model using the native XGBoost format
    xgb_model = xgb.XGBClassifier()
    xgb_model.load_model(MODEL_PATH)
    log.info("🧠 XGBoost Model loaded successfully from JSON!")
except Exception as e:
    xgb_model = None
    log.error(f"❌ Failed to load XGBoost model: {e}")

def get_ml_probability(df):
    if xgb_model is None:
        return 0.5 
    try:
        latest = df.iloc[-1]
        features = pd.DataFrame([{
            'close': latest['closePrice'],
            'volume': latest['lastTradedVolume'],
            'rsi': latest['rsi'],
            'ema9': latest['ema9'],
            'ema21': latest['ema21'],
            'atr': latest['atr'],
            'candle_size': latest['candle_size']
        }])
        prob_up = xgb_model.predict_proba(features)[0][1]
        return prob_up
    except Exception as e:
        log.error(f"❌ ML Prediction Error: {e}")
        return 0.5
