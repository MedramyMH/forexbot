import yfinance as yf
import pandas as pd
import requests
import ta
from datetime import datetime
import time
import numpy as np
import warnings
import ssl
import urllib3

# Disable SSL warnings
warnings.filterwarnings('ignore')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Telegram Configuration
TELEGRAM_BOT_TOKEN = "8218951767:AAEwkLJ41S2tEdRvJtZPIWU2PS3Jz93g1dE"
TELEGRAM_CHAT_ID = "1454104544"

# Forex Symbols
FOREX_SYMBOLS = [
    'EURUSD=X', 'GBPUSD=X', 'USDJPY=X', 'USDCHF=X',
    'AUDUSD=X', 'USDCAD=X', 'NZDUSD=X', 'EURJPY=X',
    'GBPJPY=X', 'EURGBP=X', 'EURCHF=X', 'AUDJPY=X'
]

# Create unverified SSL context
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

def send_telegram_message(message):
    """Send message to Telegram with SSL verification disabled"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        'chat_id': TELEGRAM_CHAT_ID,
        'text': message,
        'parse_mode': 'HTML'
    }
    try:
        # Use session with SSL verification disabled
        session = requests.Session()
        session.verify = False
        response = session.post(url, data=payload, timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"Error sending Telegram message: {e}")
        return False

def calculate_indicators(data):
    """Calculate all technical indicators"""
    try:
        if len(data) < 200:
            return None
            
        df = data.copy()
        
        # Convert to proper format for ta library
        close_series = pd.Series(df['Close'].values.flatten())
        high_series = pd.Series(df['High'].values.flatten())
        low_series = pd.Series(df['Low'].values.flatten())
        
        # EMAs
        df['EMA50'] = ta.trend.ema_indicator(close_series, window=50)
        df['EMA200'] = ta.trend.ema_indicator(close_series, window=200)
        
        # Parabolic SAR
        sar_indicator = ta.trend.PSARIndicator(
            high=high_series,
            low=low_series, 
            close=close_series
        )
        df['SAR'] = sar_indicator.psar()
        
        # ADX
        adx_indicator = ta.trend.ADXIndicator(
            high=high_series,
            low=low_series,
            close=close_series,
            window=14
        )
        df['ADX'] = adx_indicator.adx()
        
        # RSI
        df['RSI'] = ta.momentum.rsi(close_series, window=14)
        
        # Fractals
        df = calculate_fractals(df)
        
        return df
        
    except Exception as e:
        print(f"Error calculating indicators: {e}")
        return None

def calculate_fractals(df):
    """Calculate fractal indicators"""
    try:
        df['Fractal_Up'] = False
        df['Fractal_Down'] = False
        
        high_values = df['High'].values
        low_values = df['Low'].values
        
        if len(high_values.shape) > 1:
            high_values = high_values.flatten()
        if len(low_values.shape) > 1:
            low_values = low_values.flatten()
        
        for i in range(2, len(df)-2):
            # Bearish Fractal (High)
            if (high_values[i] > high_values[i-2] and 
                high_values[i] > high_values[i-1] and 
                high_values[i] > high_values[i+1] and 
                high_values[i] > high_values[i+2]):
                df.iloc[i, df.columns.get_loc('Fractal_Down')] = True
            
            # Bullish Fractal (Low)
            if (low_values[i] < low_values[i-2] and 
                low_values[i] < low_values[i-1] and 
                low_values[i] < low_values[i+1] and 
                low_values[i] < low_values[i+2]):
                df.iloc[i, df.columns.get_loc('Fractal_Up')] = True
        
        return df
    except Exception as e:
        print(f"Error calculating fractals: {e}")
        return df

def check_strategy(symbol, df):
    """Check for strategy signals"""
    try:
        if df is None or len(df) < 200:
            return None
        
        current_idx = df.index[-1]
        current = df.loc[current_idx]
        
        current_close = float(current['Close'])
        current_ema50 = float(current['EMA50'])
        current_ema200 = float(current['EMA200'])
        current_sar = float(current['SAR'])
        current_adx = float(current['ADX'])
        current_rsi = float(current['RSI'])
        
        if any(pd.isna([current_ema50, current_ema200, current_sar, current_adx, current_rsi])):
            return None
        
        trend_up = current_ema50 > current_ema200
        trend_down = current_ema50 < current_ema200
        sar_below = current_close > current_sar
        sar_above = current_close < current_sar
        adx_strong = current_adx > 20
        rsi_not_overbought = current_rsi < 70
        rsi_not_oversold = current_rsi > 30
        
        recent_fractals_down = df[df['Fractal_Down']].tail(10)
        recent_fractals_up = df[df['Fractal_Up']].tail(10)
        
        # CALL (BUY) Signal
        if (trend_up and sar_below and adx_strong and rsi_not_overbought and 
            len(recent_fractals_down) > 0):
            highest_fractal = recent_fractals_down['High'].max()
            if not pd.isna(highest_fractal) and current_close > highest_fractal:
                return "CALL"
        
        # PUT (SELL) Signal
        elif (trend_down and sar_above and adx_strong and rsi_not_oversold and 
              len(recent_fractals_up) > 0):
            lowest_fractal = recent_fractals_up['Low'].min()
            if not pd.isna(lowest_fractal) and current_close < lowest_fractal:
                return "PUT"
        
        return None
        
    except Exception as e:
        print(f"Error checking strategy for {symbol}: {e}")
        return None

def get_forex_data(symbol):
    """Get forex data with SSL verification disabled"""
    try:
        # Try with SSL verification disabled
        import ssl
        ssl._create_default_https_context = ssl._create_unverified_context
        
        # Download data with disabled SSL verification
        data = yf.download(
            symbol, 
            period='2d',
            interval='1m',
            progress=False,
            auto_adjust=True
        )
        
        if data.empty or len(data) < 200:
            print(f"Not enough data for {symbol}")
            return None
            
        return data
        
    except Exception as e:
        print(f"Error downloading data for {symbol}: {e}")
        return None

def get_forex_data_alternative(symbol):
    """Alternative method to get forex data using different approach"""
    try:
        # Try using ticker with session
        ticker = yf.Ticker(symbol)
        data = ticker.history(period='2d', interval='1m')
        
        if data.empty or len(data) < 200:
            return None
            
        return data
    except Exception as e:
        print(f"Alternative method failed for {symbol}: {e}")
        return None

def get_forex_data_simple(symbol):
    """Simple method using longer timeframes"""
    try:
        # Use longer timeframe and resample
        data = yf.download(
            symbol, 
            period='5d',  # Longer period
            interval='5m',  # 5-minute data
            progress=False,
            auto_adjust=True
        )
        
        if data.empty:
            return None
            
        # Resample to 1-minute (approximate)
        data_resampled = data.resample('1min').ffill()
        
        if len(data_resampled) < 200:
            return None
            
        return data_resampled.tail(500)  # Return last 500 periods
        
    except Exception as e:
        print(f"Simple method failed for {symbol}: {e}")
        return None

def monitor_forex_signals():
    """Main function to monitor forex signals"""
    print("Starting Forex Strategy Monitor...")
    print("Monitoring symbols:", [s.replace('=X', '') for s in FOREX_SYMBOLS])
    
    # Test Telegram connection
    test_msg = "🤖 Forex Strategy Monitor Started Successfully!\nMonitoring: " + ", ".join([s.replace('=X', '') for s in FOREX_SYMBOLS])
    if send_telegram_message(test_msg):
        print("✅ Telegram connection test passed!")
    else:
        print("❌ Telegram connection test failed - continuing without Telegram")
    
    recent_signals = {}
    cycle_count = 0
    
    while True:
        try:
            signals_found = 0
            cycle_count += 1
            
            print(f"\n--- Cycle {cycle_count} - {datetime.now().strftime('%H:%M:%S')} ---")
            
            for symbol in FOREX_SYMBOLS:
                try:
                    # Try multiple data sources
                    data = None
                    
                    # Method 1: Standard download
                    data = get_forex_data(symbol)
                    
                    # Method 2: Alternative if first fails
                    if data is None:
                        print(f"Trying alternative method for {symbol.replace('=X', '')}")
                        data = get_forex_data_alternative(symbol)
                    
                    # Method 3: Simple method if others fail
                    if data is None:
                        print(f"Trying simple method for {symbol.replace('=X', '')}")
                        data = get_forex_data_simple(symbol)
                    
                    if data is None:
                        print(f"❌ All data methods failed for {symbol.replace('=X', '')}")
                        continue
                    
                    # Calculate indicators
                    data_with_indicators = calculate_indicators(data)
                    if data_with_indicators is None:
                        print(f"❌ Could not calculate indicators for {symbol.replace('=X', '')}")
                        continue
                    
                    # Check strategy
                    signal = check_strategy(symbol, data_with_indicators)
                    
                    if signal:
                        current_price = float(data_with_indicators['Close'].iloc[-1])
                        adx_value = float(data_with_indicators['ADX'].iloc[-1])
                        rsi_value = float(data_with_indicators['RSI'].iloc[-1])
                        ema50 = float(data_with_indicators['EMA50'].iloc[-1])
                        ema200 = float(data_with_indicators['EMA200'].iloc[-1])
                        sar = float(data_with_indicators['SAR'].iloc[-1])
                        
                        signal_key = f"{symbol}_{signal}"
                        current_time = time.time()
                        
                        if signal_key not in recent_signals or current_time - recent_signals[signal_key] > 900:
                            
                            message = f"""
🚨 <b>FOREX SIGNAL DETECTED</b> 🚨

<b>Symbol:</b> {symbol.replace('=X', '')}
<b>Signal:</b> {signal}
<b>Price:</b> {current_price:.5f}
<b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

<b>Technical Indicators:</b>
• ADX: {adx_value:.2f} (Trend Strength)
• RSI: {rsi_value:.2f}
• EMA50: {ema50:.5f}
• EMA200: {ema200:.5f}
• SAR: {sar:.5f}

<b>Strategy Rules:</b>
• Trend following with EMA 50/200
• Parabolic SAR confirmation  
• ADX > 20 for trend strength
• Fractal breakout entry

⏰ <i>Trade duration: 3-5 minutes</i>
⚠️ <i>Use proper risk management</i>
                            """
                            
                            if send_telegram_message(message):
                                print(f"✅ Signal sent for {symbol.replace('=X', '')}: {signal}")
                                recent_signals[signal_key] = current_time
                                signals_found += 1
                            else:
                                print(f"❌ Failed to send signal for {symbol.replace('=X', '')}")
                    else:
                        print(f"✅ No signal for {symbol.replace('=X', '')}")
                    
                    time.sleep(2)  # Longer delay between symbols
                    
                except Exception as e:
                    print(f"❌ Error processing {symbol}: {e}")
                    continue
            
            if signals_found == 0:
                print(f"⏳ No signals found in this cycle")
            else:
                print(f"🎯 Found {signals_found} signal(s) in this cycle")
                
            print(f"🕒 Waiting 2 minutes for next cycle...")
            time.sleep(120)  # Wait 2 minutes before next cycle
            
        except KeyboardInterrupt:
            print("\n🛑 Monitoring stopped by user")
            break
        except Exception as e:
            print(f"❌ Error in main loop: {e}")
            time.sleep(60)

# Alternative: Use a free Forex API as backup
def get_forex_api_data(symbol):
    """Get forex data from free API (fallback)"""
    try:
        # Remove =X from symbol for API
        clean_symbol = symbol.replace('=X', '')
        
        # Using free forex API (example)
        api_url = f"https://api.freeforexapi.com/v1/latest?base={clean_symbol[:3]}&symbols={clean_symbol[3:]}"
        
        session = requests.Session()
        session.verify = False
        response = session.get(api_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            # This would need to be adapted to get historical data
            # For now, this is just a placeholder for API integration
            print(f"API data for {clean_symbol}: {data}")
        return None
        
    except Exception as e:
        print(f"API method failed: {e}")
        return None

if __name__ == "__main__":
    # Add environment variable to bypass SSL
    import os
    os.environ['CURL_CA_BUNDLE'] = ""
    
    monitor_forex_signals()