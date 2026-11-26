import os
from dotenv import load_dotenv

load_dotenv()


def _b(name, default):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes")


API_KEY = os.getenv("BYBIT_API_KEY", "")
API_SECRET = os.getenv("BYBIT_API_SECRET", "")
TESTNET = _b("BYBIT_TESTNET", True)
DRY_RUN = _b("DRY_RUN", True)

SYMBOLS = [s.strip() for s in os.getenv("SYMBOLS", "BTCUSDT").split(",") if s.strip()]
RISK_PER_TRADE = float(os.getenv("RISK_PER_TRADE", 0.01))
RR = float(os.getenv("RR", 2.0))
MAX_DAILY_LOSS = float(os.getenv("MAX_DAILY_LOSS", 0.03))
MAX_LEVERAGE = int(os.getenv("MAX_LEVERAGE", 3))
POLL_SECONDS = int(os.getenv("POLL_SECONDS", 60))

TREND_TF = "60"   # 1h — направление тренда
ENTRY_TF = "15"   # 15m — точка входа
ATR_STOP_MULT = 1.5
