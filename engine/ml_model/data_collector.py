import requests
import pandas as pd
import time
import os

def download_historical_data():
    print("🚀 Starting 10-year BTC 15m data download from Binance...")
    
    symbol = 'BTCUSDT'
    interval = '15m'
    
    # Start date: August 2017 (When Binance started)
    start_time = int(pd.Timestamp('2017-08-17').timestamp() * 1000)
    end_time = int(pd.Timestamp.now().timestamp() * 1000)
    
    all_data = []
    
    while start_time < end_time:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit=1000&startTime={start_time}"
        
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if not data:
                break
                
            all_data.extend(data)
            
            # Move start_time to the time of the last fetched candle
            start_time = data[-1][0] + 1
            
            # Print progress
            current_date = pd.to_datetime(start_time, unit='ms').strftime('%Y-%m-%d')
            print(f"⏳ Downloaded up to: {current_date} | Total candles: {len(all_data)}")
            
            # Be polite to the API
            time.sleep(0.5)
            
        except Exception as e:
            print(f"❌ Error: {e}")
            time.sleep(2)
            
    print("✅ Download complete! Formatting data...")
    
    # Format the data into a pandas DataFrame
    df = pd.DataFrame(all_data, columns=[
        'timestamp', 'open', 'high', 'low', 'close', 'volume', 
        'close_time', 'quote_asset_volume', 'number_of_trades', 
        'taker_buy_base_asset_volume', 'taker_buy_quote_asset_volume', 'ignore'
    ])
    
    # Convert to numeric
    cols = ['open', 'high', 'low', 'close', 'volume']
    df[cols] = df[cols].apply(pd.to_numeric, errors='coerce')
    
    # Convert timestamp to datetime
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    
    # Keep only the important columns
    df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
    
    # Save to CSV
    filename = "btc_15m_10years.csv"
    df.to_csv(filename, index=False)
    
    print(f"🎉 Successfully saved {len(df)} candles to {filename}!")
    print(f"📁 File size: {os.path.getsize(filename) / (1024*1024):.2f} MB")

if __name__ == "__main__":
    download_historical_data()
