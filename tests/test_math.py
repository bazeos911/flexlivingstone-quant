import pandas as pd
import numpy as np
import sys
import os

# Add the root folder to the path so we can import trading_bot
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trading_bot.indicators.math_layer import compute_rsi, compute_adx

def test_math_layer():
    # Create 100 candles of fake data (a strong uptrend)
    # This is enough data for the 14-period ADX to calculate properly
    prices = list(range(10, 110, 1)) # 10, 11, 12 ... 109 (100 items)
    
    data = {
        "highPrice": [p + 2 for p in prices],
        "lowPrice":  [p - 2 for p in prices],
        "closePrice": prices
    }
    df = pd.DataFrame(data)

    rsi = compute_rsi(df["closePrice"])
    adx, pdi, mdi = compute_adx(df)

    # In a straight uptrend, RSI should be near 100
    assert rsi.iloc[-1] > 90, f"RSI Failed. Got {rsi.iloc[-1]}"

    # In a straight uptrend, ADX should be very high
    assert adx.iloc[-1] > 50, f"ADX Failed. Got {adx.iloc[-1]}"

    print("✅ Math Layer tests passed perfectly!")

if __name__ == "__main__":
    test_math_layer()
