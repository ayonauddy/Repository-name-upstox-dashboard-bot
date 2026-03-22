import requests
import time
import datetime

# ==============================
# 🔑 CONFIG
# ==============================
UPSTOX_ACCESS_TOKEN = "eyJ0eXAiOiJKV1QiLCJrZXlfaWQiOiJza192MS4wIiwiYWxnIjoiSFMyNTYifQ.eyJzdWIiOiI1Q0NOTkoiLCJqdGkiOiI2OWJmN2QzYzFlMjk1NjM2YzE3ZDM1YTYiLCJpc011bHRpQ2xpZW50IjpmYWxzZSwiaXNQbHVzUGxhbiI6ZmFsc2UsImlhdCI6MTc3NDE1NzExNiwiaXNzIjoidWRhcGktZ2F0ZXdheS1zZXJ2aWNlIiwiZXhwIjoxNzc0MjE2ODAwfQ.af9MOwDGJybT2EFkavXLiEty078l-7UjVAKCv5hFlV0"
TELEGRAM_BOT_TOKEN = "8665948556:AAGUJAtnzmBlHeL-nAMLWyQabU4o1gR3dm8"
CHAT_ID = "6046001640"

CHECK_INTERVAL = 60  # 1 min

# ==============================
# 📩 TELEGRAM
# ==============================
def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    params = {
        "chat_id": CHAT_ID,
        "text": message
    }
    requests.get(url, params=params)

# ==============================
# 📊 FETCH DATA
# ==============================
def fetch_data():
    url = "https://api.upstox.com/v2/option/chain"
    headers = {"Authorization": f"Bearer {UPSTOX_ACCESS_TOKEN}"}
    params = {"instrument_key": "NSE_INDEX|Nifty 50"}

    try:
        res = requests.get(url, headers=headers, params=params)
        return res.json()
    except:
        return None

# ==============================
# 🧠 CORE CALCULATION
# ==============================
def analyze(data):
    option_chain = data.get("data", [])
    if not option_chain:
        return None

    # ATM Calculation
    strikes = [x["strike_price"] for x in option_chain]
    spot = sum(strikes) / len(strikes)
    atm = min(strikes, key=lambda x: abs(x - spot))

    # 5 & 10 strike selection
    sorted_strikes = sorted(option_chain, key=lambda x: abs(x["strike_price"] - atm))
    s5 = sorted_strikes[:5]
    s10 = sorted_strikes[:10]

    def calc(strikes):
        call_oi = put_oi = call_chg = put_chg = call_vol = put_vol = 0

        for s in strikes:
            ce = s.get("CE", {})
            pe = s.get("PE", {})

            call_oi += ce.get("oi", 0)
            put_oi += pe.get("oi", 0)

            call_chg += ce.get("oi_change", 0)
            put_chg += pe.get("oi_change", 0)

            call_vol += ce.get("volume", 0)
            put_vol += pe.get("volume", 0)

        return call_oi, put_oi, call_chg, put_chg, call_vol, put_vol

    c5 = calc(s5)
    c10 = calc(s10)

    # ======================
    # 🧠 LOGIC
    # ======================
    dominance5 = (c5[1] / (c5[0] + c5[1])) * 100 if (c5[0]+c5[1]) else 0
    dominance10 = (c10[1] / (c10[0] + c10[1])) * 100 if (c10[0]+c10[1]) else 0

    if c5[3] > c5[2]:
        bias = "BEARISH"
        strike = f"{atm} PE"
    else:
        bias = "BULLISH"
        strike = f"{atm} CE"

    strength = "STRONG" if abs(c5[3] - c5[2]) > 50000 else "MEDIUM"

    confidence = round(max(dominance5, dominance10), 2)

    trap = "YES" if abs(c5[3] - c5[2]) < 10000 else "NO"
    momentum = "YES" if confidence > 60 else "NO"

    return {
        "bias": bias,
        "strength": strength,
        "confidence": confidence,
        "dom5": round(dominance5, 2),
        "dom10": round(dominance10, 2),
        "trap": trap,
        "momentum": momentum,
        "atm": atm,
        "strike": strike,
        "c5": c5,
        "c10": c10
    }

# ==============================
# 🧾 FORMAT MESSAGE
# ==============================
def format_message(d):

    msg = f"""
📊 MARKET BIAS : {d['bias']}
🔥 STRENGTH    : {d['strength']}
🎯 CONFIDENCE  : {d['confidence']}%

📊 DOMINANCE (5)  : PUT {d['dom5']}%
📊 DOMINANCE (10) : PUT {d['dom10']}%

🧠 SIGNAL STRENGTH : MODERATE
⚠️ TRAP           : {d['trap']}
🚀 MOMENTUM       : {d['momentum']}

📍 SPOT PRICE : {d['atm']}
🎯 BEST STRIKE : {d['strike']}

📊 OI DATA (5 STRIKE)
Call OI       : {round(d['c5'][0]/1e7,2)} Cr
Put OI        : {round(d['c5'][1]/1e7,2)} Cr
Call OI Chg   : {round(d['c5'][2]/1e5,2)} L
Put OI Chg    : {round(d['c5'][3]/1e5,2)} L
Call Volume   : {round(d['c5'][4]/1e7,2)} Cr
Put Volume    : {round(d['c5'][5]/1e7,2)} Cr

📊 OI DATA (10 STRIKE)
Call OI       : {round(d['c10'][0]/1e7,2)} Cr
Put OI        : {round(d['c10'][1]/1e7,2)} Cr
Call OI Chg   : {round(d['c10'][2]/1e5,2)} L
Put OI Chg    : {round(d['c10'][3]/1e5,2)} L
Call Volume   : {round(d['c10'][4]/1e7,2)} Cr
Put Volume    : {round(d['c10'][5]/1e7,2)} Cr

🚀 ENTRY : WAIT
📤 EXIT  : HOLD
"""

    return msg

# ==============================
# 🔁 MAIN LOOP
# ==============================
def run():
    while True:
        now = datetime.datetime.now()

        if (now.hour == 9 and now.minute >= 15) or (10 <= now.hour <= 15):

            data = fetch_data()

            if data:
                result = analyze(data)

                if result:
                    msg = format_message(result)
                    send_telegram(msg)

        else:
            print("Market closed...")

        time.sleep(CHECK_INTERVAL)

# ==============================
# 🚀 START
# ==============================
if __name__ == "__main__":
    print("🚀 Dashboard Bot Started")
    send_telegram("📡 Dashboard Bot LIVE")
    run()