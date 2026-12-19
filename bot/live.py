"""LIVE exchange stub — deliberately NOT implemented in v1.

v1 is paper trading only.  This module exists so the seam for real order
placement is documented and clearly gated: :meth:`LiveExchange.place_order`
raises ``NotImplementedError`` and nothing in the v1 code path ever calls it.

What v2 (live trading) will need — recorded here so the milestone is not
reinvented from memory:

* **Authentication**: Independent Reserve private methods require an
  ``apiKey``, a monotonically increasing ``nonce``, and an ``HMAC-SHA256``
  signature of the request (per the exchange's API docs), sent as headers.
* **API keys**: must be IP-whitelisted to the owner's fixed IP, stored outside
  the repo and outside config files (environment variable or OS secret
  store), and never logged.  **No credentials are read anywhere in v1.**
* **Idempotency**: every order carries a ``clientId`` so retries can never
  double-submit.  v1 will reuse the order id from :mod:`bot.order` as the
  clientId.
* **Order lifecycle**: submit -> poll order status -> handle partial fills /
  cancels; reconcile exchange state against the local journal on startup.
* **Safety rails**: the existing :mod:`bot.risk` limits must gate live orders
  too, plus a manual arming step (e.g. ``--i-understand-live-trading``) and a
  per-day spend ceiling well below the paper defaults.
* **Exchange abstraction**: the :class:`bot.feed.MarketFeed` interface stays;
  a live execution adapter implements the same shape as :class:`PaperBroker`
  so the engine does not care which one it drives.  BTC Markets is the
  fallback venue if Independent Reserve is unavailable.
"""

from __future__ import annotations


class LiveExchange:
    """Stub for v2 live order placement.  Raises for every real action."""

    name = "live"

    def __init__(self, *args, **kwargs) -> None:
        # Constructing the stub is harmless; it simply refuses to do anything.
        raise NotImplementedError("v2 milestone - not implemented in v1")

    def place_order(self, side: str, quantity_btc: float | None = None,
                    amount_aud: float | None = None, client_id: str | None = None):
        """Place a real order on the exchange.

        Raises
        ------
        NotImplementedError
            Always, in v1.  See the module docstring for what v2 requires.
        """
        raise NotImplementedError("v2 milestone - not implemented in v1")