"""Exception hierarchy for the bot.

Keeping a small, explicit error tree means the CLI can exit cleanly and the
engine can journal failures with a stable type name.
"""

from __future__ import annotations


class BotError(Exception):
    """Base class for all bot errors."""


class ConfigError(BotError):
    """Raised when the configuration file is missing, malformed or invalid."""


class FeedError(BotError):
    """Raised when a market-data feed cannot provide data.

    The engine catches this to trigger the graceful fallback to the bundled
    sample feed (when the configured source is ``auto``).
    """


class BrokerError(BotError):
    """Raised when the paper broker cannot execute an order (e.g. insufficient
    cash or insufficient BTC balance)."""


class InsufficientFundsError(BrokerError):
    """Raised when an order exceeds available cash or BTC balance."""