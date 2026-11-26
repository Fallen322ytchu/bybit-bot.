"""Трендовая стратегия: торгуем только по тренду, вход по подтверждению после отката.

Лонг:  1h EMA50 > EMA200 и цена выше EMA200  ->  на 15m откат к EMA20 и
       закрытие свечи выше EMA20 и выше максимума предыдущей свечи (подтверждение).
Шорт:  зеркально.
Нет сетапа — нет сделки.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


@dataclass
class Signal:
    side: str          # "Buy" | "Sell" | "None"
    entry: float
    stop: float
    take: float
    long_pct: int
    short_pct: int
    reason: str


def analyze(trend_df: pd.DataFrame, entry_df: pd.DataFrame, rr: float, atr_mult: float) -> Signal:
    """Оба датафрейма — только ЗАКРЫТЫЕ свечи, от старых к новым."""
    t = trend_df.copy()
    t["e50"], t["e200"] = ema(t["close"], 50), ema(t["close"], 200)
    tl = t.iloc[-1]
    up = tl.e50 > tl.e200 and tl.close > tl.e200
    down = tl.e50 < tl.e200 and tl.close < tl.e200

    e = entry_df.copy()
    e["e20"], e["rsi"], e["atr"] = ema(e["close"], 20), rsi(e["close"]), atr(e)
    c, p = e.iloc[-1], e.iloc[-2]

    pulled_long = p["low"] <= p["e20"] or e.iloc[-3]["low"] <= e.iloc[-3]["e20"]
    pulled_short = p["high"] >= p["e20"] or e.iloc[-3]["high"] >= e.iloc[-3]["e20"]
    long_ok = up and pulled_long and c.close > c.e20 and c.close > p["high"] and 45 <= c.rsi <= 68
    short_ok = down and pulled_short and c.close < c.e20 and c.close < p["low"] and 32 <= c.rsi <= 55

    # простая оценка перекоса в процентах (для отчёта)
    ls = 50 + (25 if up else -25 if down else 0) + (10 if c.close > c.e20 else -10) + (10 if c.rsi > 50 else -10)
    long_pct = int(max(5, min(95, ls)))
    short_pct = 100 - long_pct

    risk = float(c.atr) * atr_mult
    entry = float(c.close)
    if long_ok:
        return Signal("Buy", entry, entry - risk, entry + risk * rr, long_pct, short_pct,
                      "тренд 1h вверх + откат к EMA20 + подтверждение пробоем максимума")
    if short_ok:
        return Signal("Sell", entry, entry + risk, entry - risk * rr, long_pct, short_pct,
                      "тренд 1h вниз + откат к EMA20 + подтверждение пробоем минимума")
    return Signal("None", entry, 0, 0, long_pct, short_pct, "нет сетапа — нет сделки")
