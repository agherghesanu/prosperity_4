# IMC Prosperity 4 — Backtester & Optimizer Toolkit

A local backtesting and parameter optimization suite for [IMC Prosperity 4](https://prosperity.imc.com/) trading algorithms. Includes a Python backtester, a C++ grid-search optimizer, data analysis tools, and an interactive HTML visualizer.

## Overview

This toolkit lets you develop, test, and optimize your Prosperity 4 trading algorithm locally before submitting to the platform. It reads the same CSV data files provided by the competition and simulates the trading environment.

### What's included

| Tool | Language | Purpose |
|------|----------|---------|
| `backtester.py` | Python | Full simulation engine — matches orders against order book + market trades |
| `optimizer.cpp` | C++ | Grid-search over thousands of parameter combinations in ~2 minutes |
| `prosperity4_analysis.py` | Python | Statistical analysis of price/trade data (autocorrelation, distributions, spreads) |
| `bot_analyzer.py` | Python | Detects bot trading patterns (Olivia-like behavior, hidden takers, periodicity) |
| `visualizer.py` | Python | Generates an interactive HTML dashboard from CSV data |
| `datamodel.py` | Python | Prosperity API data model (TradingState, Order, OrderDepth, etc.) |
| `logger.py` | Python | Visualizer-compatible logging for use inside your Trader class |

## Quick Start

### Prerequisites

```bash
pip install pandas numpy matplotlib scipy
```

For the C++ optimizer:
```bash
# Linux / WSL
sudo apt install g++

# Or use any C++17 compiler (GCC, Clang, MSVC)
```

### 1. Analyze your data

```bash
# Statistical analysis + plots
python prosperity4_analysis.py

# Bot behavior detection
python bot_analyzer.py prices_round_0_day_-1.csv trades_round_0_day_-1.csv

# Interactive dashboard (open dashboard.html in browser)
python visualizer.py prices_round_0_day_-1.csv trades_round_0_day_-1.csv
```

### 2. Backtest your algorithm

```bash
python backtester.py <your_trader.py> <prices.csv> <trades.csv>
```

Example:
```bash
python backtester.py trader.py prices_round_0_day_-1.csv trades_round_0_day_-1.csv
```

Output:
- PnL per product and total
- Trade count and final positions
- `backtest_results.png` — PnL and position charts
- `backtest_trades.csv` — every trade executed
- `backtest_pnl.csv` — PnL at every timestamp

### 3. Optimize parameters (C++)

```bash
# Compile
g++ -O2 -std=c++17 -o optimizer optimizer.cpp

# Run on one day
./optimizer prices_round_0_day_-1.csv trades_round_0_day_-1.csv

# Run on multiple days (recommended — tests robustness)
./optimizer prices_round_0_day_-1.csv trades_round_0_day_-1.csv prices_round_0_day_-2.csv trades_round_0_day_-2.csv
```

The optimizer tests 10,000 parameter combinations across all provided days in ~2 minutes and reports:
- **Top 25 by average PnL** — best overall performance
- **Top 10 most robust** — highest worst-day PnL (guards against overfitting)
- `optimization_results.csv` — full results for every combination

## How the Backtester Works

Each of the 10,000 timestamps in a trading day is simulated as follows:

1. **Build the order book** from the prices CSV (bid/ask levels and volumes)
2. **Call your `Trader.run()`** method with a `TradingState` object
3. **Match your orders** against the order book:
   - Buy orders match against asks (ascending price)
   - Sell orders match against bids (descending price)
4. **Match remaining orders against market trades** — if a bot-to-bot trade happened at a price that crosses your passive quote, you get filled at your price
5. **Update position and cash**, calculate PnL = cash + position x mid_price

### Order Matching Details

The backtester processes orders in submission order. For each order:

- **Aggressive orders** (your buy price >= best ask, or your sell price <= best bid) fill immediately against the order book at the book's price
- **Passive orders** (inside the spread) are matched against market trades from the trades CSV. If a historical trade occurred at a price that would cross your quote, you get filled at your quote price

This two-phase matching is critical — without market trade matching, passive market-making strategies show zero PnL.

### Data Format

**Prices CSV** (semicolon-delimited):
```
day;timestamp;product;bid_price_1;bid_volume_1;bid_price_2;bid_volume_2;bid_price_3;bid_volume_3;ask_price_1;ask_volume_1;ask_price_2;ask_volume_2;ask_price_3;ask_volume_3;mid_price;profit_and_loss
-1;0;EMERALDS;9992;14;9990;29;;;10008;14;10010;29;;;10000.0;0.0
```

**Trades CSV** (semicolon-delimited):
```
timestamp;buyer;seller;symbol;currency;price;quantity
3200;;;EMERALDS;XIRECS;9992.0;8
```

### Writing a Compatible Trader

Your trader must follow the Prosperity API:

```python
from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import json

class Trader:
    def run(self, state: TradingState):
        result = {}       # Dict[str, List[Order]]
        conversions = 0   # int
        traderData = ""   # str (JSON for persistence)

        for product in state.order_depths:
            orders = []
            # ... generate orders ...
            result[product] = orders

        return result, conversions, traderData
```

Key rules:
- `Order(symbol, price, quantity)` — positive quantity = buy, negative = sell
- Prices must be integers
- Instance variables do NOT persist between iterations on the real platform — use `traderData` (JSON string)
- Allowed imports: `pandas`, `numpy`, `statistics`, `math`, `typing`, `json`, `jsonpickle`
- Timeout: <900ms per `run()` call

## Known Limitations

### Backtester vs Real Platform

| Aspect | Backtester | Real Platform |
|--------|-----------|---------------|
| Passive fill rate | Only from historical market trades | Bots actively hit your quotes (much higher) |
| PnL calculation | Uses mid-price | Uses hidden internal fair value |
| Bot reactions | Static — replays historical behavior | Dynamic — bots react to your quotes |
| Day length | Matches CSV (typically 10,000 ticks) | Can vary (observed: 2,000 ticks in tutorial) |
| Absolute PnL | ~7-10x lower than platform | Ground truth |
| Relative ranking | Good for parameter comparison | Perfect |

### Practical Guidance

- **Use the backtester** to eliminate bad strategies and tune parameters
- **Use the platform** to choose between strategies that backtest similarly
- **Don't overfit** to backtest numbers — strategies within 20% of each other may perform identically on the platform
- **Test across multiple days** to ensure robustness

## C++ Optimizer Parameter Grid

The default grid (modify in `optimizer.cpp` and recompile):

```
EMERALDS:
  mm_edge:    [1, 2, 3, 4, 5]           — distance from fair for passive quotes
  max_inv:    [10, 15, 20, 30, 40]       — inventory flattening threshold

TOMATOES:
  mm_edge:    [1, 2, 3, 4]              — quote distance from fair
  ema_alpha:  [0.2, 0.3, 0.4, 0.5, 0.6] — EMA smoothing factor
  take_thresh:[0.0, 0.5, 1.0, 1.5]      — minimum edge for aggressive taking
  skew_factor:[2, 3, 4, 5, 6]           — inventory skew strength
```

## Project Structure

```
prosperity/
├── backtester.py              # Python backtester
├── optimizer.cpp              # C++ parameter optimizer
├── datamodel.py               # Prosperity API data model
├── logger.py                  # Visualizer-compatible logger
├── prosperity4_analysis.py    # Statistical analysis
├── bot_analyzer.py            # Bot pattern detection
├── visualizer.py              # HTML dashboard generator
├── trader.py                  # Your trading algorithm
├── prices_round_0_day_-1.csv  # Price data (not included — download from Prosperity)
├── prices_round_0_day_-2.csv
├── trades_round_0_day_-1.csv  # Trade data (not included)
└── trades_round_0_day_-2.csv
```

## Credits

Built for [IMC Prosperity 4](https://prosperity.imc.com/) (2026). Inspired by:
- [jmerle/imc-prosperity-3-backtester](https://github.com/jmerle/imc-prosperity-3-backtester)
- [TimoDiehm/imc-prosperity-3](https://github.com/TimoDiehm/imc-prosperity-3) (Frankfurt Hedgehogs, 2nd place global)
- [jmerle/imc-prosperity-3-visualizer](https://github.com/jmerle/imc-prosperity-3-visualizer)

## License

MIT
