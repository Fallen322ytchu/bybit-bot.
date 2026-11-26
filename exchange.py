import math
import pandas as pd
from pybit.unified_trading import HTTP
import config


class Bybit:
    def __init__(self):
        self.s = HTTP(testnet=config.TESTNET, api_key=config.API_KEY, api_secret=config.API_SECRET)
        self._info = {}

    def candles(self, symbol: str, interval: str, limit: int = 300) -> pd.DataFrame:
        rows = self.s.get_kline(category="linear", symbol=symbol, interval=interval, limit=limit)["result"]["list"]
        df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume", "turnover"])
        df = df.astype({c: float for c in ["open", "high", "low", "close", "volume"]})
        df["ts"] = pd.to_datetime(df["ts"].astype("int64"), unit="ms")
        df = df.sort_values("ts").reset_index(drop=True)
        return df.iloc[:-1]  # убираем формирующуюся свечу

    def equity(self) -> float:
        r = self.s.get_wallet_balance(accountType="UNIFIED")["result"]["list"][0]
        return float(r["totalEquity"])

    def has_position(self, symbol: str) -> bool:
        pos = self.s.get_positions(category="linear", symbol=symbol)["result"]["list"]
        return any(float(p["size"]) > 0 for p in pos)

    def info(self, symbol: str):
        if symbol not in self._info:
            i = self.s.get_instruments_info(category="linear", symbol=symbol)["result"]["list"][0]
            self._info[symbol] = (
                float(i["lotSizeFilter"]["qtyStep"]),
                float(i["lotSizeFilter"]["minOrderQty"]),
                float(i["priceFilter"]["tickSize"]),
            )
        return self._info[symbol]

    def set_leverage(self, symbol: str, lev: int):
        try:
            self.s.set_leverage(category="linear", symbol=symbol, buyLeverage=str(lev), sellLeverage=str(lev))
        except Exception:
            pass  # уже установлено

    @staticmethod
    def _round(x: float, step: float, down=True) -> float:
        n = math.floor(x / step) if down else round(x / step)
        return round(n * step, 10)

    def size_and_prices(self, symbol, equity, entry, stop, take):
        qty_step, min_qty, tick = self.info(symbol)
        risk_usd = equity * config.RISK_PER_TRADE
        qty = self._round(risk_usd / abs(entry - stop), qty_step)
        # ограничение плечом
        max_qty = self._round(equity * config.MAX_LEVERAGE / entry, qty_step)
        qty = min(qty, max_qty)
        if qty < min_qty:
            return None
        return qty, self._round(stop, tick, False), self._round(take, tick, False)

    def market_with_sl_tp(self, symbol, side, qty, sl, tp):
        return self.s.place_order(
            category="linear", symbol=symbol, side=side, orderType="Market", qty=str(qty),
            stopLoss=str(sl), takeProfit=str(tp), slTriggerBy="LastPrice", tpTriggerBy="LastPrice",
            positionIdx=0,
        )
