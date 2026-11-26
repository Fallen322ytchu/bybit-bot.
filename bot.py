import logging
import time
from datetime import datetime, timezone

import config
from exchange import Bybit
from strategy import analyze

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bot")


def main():
    ex = Bybit()
    mode = "DRY_RUN" if config.DRY_RUN else ("TESTNET" if config.TESTNET else "LIVE")
    log.info("Старт. Режим: %s. Пары: %s", mode, config.SYMBOLS)

    day = datetime.now(timezone.utc).date()
    start_equity = ex.equity() if config.API_KEY else 1000.0
    last_candle = {}

    while True:
        try:
            today = datetime.now(timezone.utc).date()
            if today != day:
                day, start_equity = today, ex.equity()

            equity = ex.equity() if config.API_KEY else start_equity
            if equity <= start_equity * (1 - config.MAX_DAILY_LOSS):
                log.warning("Дневной лимит убытка достигнут (%.2f). Пауза до завтра.", equity)
                time.sleep(600)
                continue

            for sym in config.SYMBOLS:
                trend = ex.candles(sym, config.TREND_TF)
                entry = ex.candles(sym, config.ENTRY_TF)
                ts = entry["ts"].iloc[-1]
                if last_candle.get(sym) == ts:
                    continue  # эту свечу уже разбирали
                last_candle[sym] = ts

                sig = analyze(trend, entry, config.RR, config.ATR_STOP_MULT)
                log.info("%s | лонг %d%% / шорт %d%% | %s", sym, sig.long_pct, sig.short_pct, sig.reason)
                if sig.side == "None":
                    continue
                if config.API_KEY and ex.has_position(sym):
                    log.info("%s: позиция уже открыта, пропуск", sym)
                    continue

                calc = ex.size_and_prices(sym, equity, sig.entry, sig.stop, sig.take)
                if not calc:
                    log.info("%s: объём меньше минимального, пропуск", sym)
                    continue
                qty, sl, tp = calc
                log.info("СИГНАЛ %s %s qty=%s вход~%.4f SL=%s TP=%s (риск %.1f%%, R:R 1:%.1f)",
                         sig.side, sym, qty, sig.entry, sl, tp, config.RISK_PER_TRADE * 100, config.RR)

                if config.DRY_RUN:
                    continue
                ex.set_leverage(sym, config.MAX_LEVERAGE)
                log.info("Ордер: %s", ex.market_with_sl_tp(sym, sig.side, qty, sl, tp))
        except Exception as e:  # сеть/лимиты — не падаем
            log.exception("Ошибка цикла: %s", e)
        time.sleep(config.POLL_SECONDS)


if __name__ == "__main__":
    main()
