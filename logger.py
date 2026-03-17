"""
IMC Prosperity 4 - Visualizer-Compatible Logger
=================================================
Drop this into your trader.py to produce logs compatible with
jmerle's Prosperity Visualizer (https://jmerle.github.io/imc-prosperity-3-visualizer/).

Usage in your Trader class:
    
    from logger import Logger
    
    logger = Logger()
    
    class Trader:
        def run(self, state: TradingState):
            result = {}
            # ... your logic ...
            
            logger.print("My custom debug info")
            logger.print(f"Fair value estimate: {fair}")
            
            logger.flush(state, result, conversions, traderData)
            return result, conversions, traderData
"""

import json
from datamodel import TradingState, Order, Trade, OrderDepth, Listing, Observation


class Logger:
    """
    Logger that outputs in the format expected by jmerle's visualizer.
    Uses print() to write to stdout which gets captured as the algorithm log.
    """

    def __init__(self):
        self.logs = ""
        self.max_log_length = 3750  # Stay under 4000 char limit

    def print(self, *objects, sep=" ", end="\n"):
        """Accumulate log messages."""
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict, conversions: int = 0,
              trader_data: str = ""):
        """
        Print the compressed state + orders in visualizer format.
        Call this at the END of your run() method.
        """
        # Truncate logs if too long
        if len(self.logs) > self.max_log_length:
            self.logs = self.logs[:self.max_log_length - 3] + "..."

        output = json.dumps({
            "state": self._compress_state(state, trader_data),
            "orders": self._compress_orders(orders),
            "conversions": conversions,
            "logs": self.logs,
        }, separators=(",", ":"), sort_keys=True)

        print(output, flush=True)
        self.logs = ""

    def _compress_state(self, state: TradingState, trader_data: str) -> dict:
        """Compress TradingState into a minimal dict."""
        compressed = {
            "t": state.timestamp,
            "td": trader_data,
            "l": {},
            "od": {},
            "ot": {},
            "mt": {},
            "p": state.position,
            "ob": {},
        }

        # Listings
        for symbol, listing in state.listings.items():
            compressed["l"][symbol] = {
                "sy": listing.symbol,
                "pr": listing.product,
                "de": listing.denomination,
            }

        # Order depths
        for symbol, od in state.order_depths.items():
            compressed["od"][symbol] = {
                "b": od.buy_orders,
                "s": od.sell_orders,
            }

        # Own trades
        for symbol, trades in state.own_trades.items():
            compressed["ot"][symbol] = [
                self._compress_trade(t) for t in trades
            ]

        # Market trades
        for symbol, trades in state.market_trades.items():
            compressed["mt"][symbol] = [
                self._compress_trade(t) for t in trades
            ]

        return compressed

    def _compress_trade(self, trade: Trade) -> dict:
        return {
            "sy": trade.symbol,
            "p": trade.price,
            "q": trade.quantity,
            "b": trade.buyer,
            "s": trade.seller,
            "t": trade.timestamp,
        }

    def _compress_orders(self, orders: dict) -> dict:
        compressed = {}
        for symbol, order_list in orders.items():
            compressed[symbol] = [
                {"sy": o.symbol, "p": o.price, "q": o.quantity}
                for o in order_list
            ]
        return compressed
