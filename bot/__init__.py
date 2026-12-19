"""bitcoin-trading-bot v1 — Australian-compliant bitcoin paper-trading bot.

v1 is PAPER TRADING ONLY:

* simulated orders filled against Independent Reserve public market data,
* no real orders, no exchange API keys, no money moves,
* every event journaled (JSONL) for ATO record-keeping exports.

Live order placement is a later milestone and lives in :mod:`bot.live` as a
clearly-marked stub that raises ``NotImplementedError``.
"""

__version__ = "1.0.0"