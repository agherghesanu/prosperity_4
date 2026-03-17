"""
IMC Prosperity 4 - Bot Behavior Analyzer
==========================================
Analyzes market trades to identify bot patterns:
  - Trading at daily extremes (Olivia-like behavior)
  - Periodic market makers
  - Taker patterns
  - Trade clustering

This is a CRITICAL tool. In Prosperity 3, detecting "Olivia" (who bought
at daily lows and sold at daily highs) was worth ~8,000 SeaShells/round.

Usage:
    python bot_analyzer.py prices_round_0_day_-1.csv trades_round_0_day_-1.csv
"""

import pandas as pd
import numpy as np
import sys
import os


def load_data(prices_file, trades_file):
    prices = pd.read_csv(prices_file, sep=";")
    trades = pd.read_csv(trades_file, sep=";")
    return prices, trades


def analyze_emeralds_trades(trades, prices):
    """Analyze EMERALDS bot trading patterns."""
    em_trades = trades[trades["symbol"] == "EMERALDS"].copy()
    em_prices = prices[prices["product"] == "EMERALDS"].copy()

    print(f"\n{'='*60}")
    print(f"  EMERALDS BOT BEHAVIOR ANALYSIS")
    print(f"{'='*60}")

    print(f"\nTotal trades: {len(em_trades)}")

    # Trade price distribution
    print(f"\nTrade price distribution:")
    price_counts = em_trades["price"].value_counts().sort_index()
    for p, c in price_counts.items():
        pct = 100 * c / len(em_trades)
        bar = "█" * int(pct / 2)
        side = "BUY (hitting ask)" if p >= 10000 else "SELL (hitting bid)"
        print(f"  {p:.0f}: {c:4d} trades ({pct:5.1f}%) {bar}  [{side}]")

    # Timing analysis
    print(f"\nInter-trade intervals:")
    intervals = em_trades["timestamp"].diff().dropna()
    print(f"  Mean: {intervals.mean():.0f} ticks")
    print(f"  Median: {intervals.median():.0f} ticks")
    print(f"  Std: {intervals.std():.0f} ticks")

    # Direction patterns
    buy_trades = em_trades[em_trades["price"] >= 10008]  # Hitting the ask
    sell_trades = em_trades[em_trades["price"] <= 9992]   # Hitting the bid
    mid_trades = em_trades[(em_trades["price"] > 9992) & (em_trades["price"] < 10008)]

    print(f"\nDirection breakdown:")
    print(f"  Buy (at ask 10008): {len(buy_trades)} trades, "
          f"avg qty {buy_trades['quantity'].mean():.1f}")
    print(f"  Sell (at bid 9992): {len(sell_trades)} trades, "
          f"avg qty {sell_trades['quantity'].mean():.1f}")
    if len(mid_trades) > 0:
        print(f"  Mid (inside spread): {len(mid_trades)} trades  *** HIDDEN TAKER OPPORTUNITY ***")
        for _, t in mid_trades.iterrows():
            print(f"    t={t['timestamp']}, price={t['price']:.0f}, qty={t['quantity']}")

    # Quantity analysis per side
    print(f"\nQuantity distribution (BUY side, hitting ask):")
    if len(buy_trades) > 0:
        qty_counts = buy_trades["quantity"].value_counts().sort_index()
        for q, c in qty_counts.items():
            print(f"  qty={q}: {c} trades")

    print(f"\nQuantity distribution (SELL side, hitting bid):")
    if len(sell_trades) > 0:
        qty_counts = sell_trades["quantity"].value_counts().sort_index()
        for q, c in qty_counts.items():
            print(f"  qty={q}: {c} trades")

    # Check for periodicity
    print(f"\n--- Periodicity Check ---")
    if len(em_trades) >= 3:
        diffs = em_trades["timestamp"].diff().dropna().values
        # Check if intervals cluster around specific values
        from collections import Counter
        rounded_diffs = [round(d / 100) * 100 for d in diffs]
        interval_counts = Counter(rounded_diffs)
        top_intervals = interval_counts.most_common(10)
        print(f"  Most common inter-trade intervals (rounded to 100):")
        for interval, count in top_intervals:
            print(f"    {interval} ticks: {count} times")


def analyze_tomatoes_trades(trades, prices):
    """Analyze TOMATOES bot trading patterns — looking for Olivia-like behavior."""
    tom_trades = trades[trades["symbol"] == "TOMATOES"].copy()
    tom_prices = prices[prices["product"] == "TOMATOES"].copy()
    tom_prices = tom_prices.sort_values("timestamp")

    print(f"\n{'='*60}")
    print(f"  TOMATOES BOT BEHAVIOR ANALYSIS")
    print(f"{'='*60}")

    print(f"\nTotal trades: {len(tom_trades)}")
    print(f"Avg quantity: {tom_trades['quantity'].mean():.1f}")
    print(f"Price range: {tom_trades['price'].min():.0f} to {tom_trades['price'].max():.0f}")

    # ---- OLIVIA DETECTION ----
    # In Prosperity 3, "Olivia" bought 15 lots at the daily minimum
    # and sold 15 lots at the daily maximum.
    # We check for trades happening AT or NEAR the running extremes.

    print(f"\n{'='*60}")
    print(f"  OLIVIA-LIKE PATTERN DETECTION")
    print(f"{'='*60}")

    # Compute running min/max of mid prices
    mid_series = tom_prices.set_index("timestamp")["mid_price"]
    running_min = mid_series.expanding().min()
    running_max = mid_series.expanding().max()

    # For each trade, check if it's near the running min or max
    extreme_trades = []
    for _, trade in tom_trades.iterrows():
        ts = trade["timestamp"]
        # Find the running min/max at this timestamp
        if ts in running_min.index:
            r_min = running_min.loc[:ts].iloc[-1]
            r_max = running_max.loc[:ts].iloc[-1]
        else:
            # Find nearest timestamp
            closest = mid_series.index[mid_series.index <= ts]
            if len(closest) == 0:
                continue
            r_min = running_min.loc[:closest[-1]].iloc[-1]
            r_max = running_max.loc[:closest[-1]].iloc[-1]

        mid_at_ts = mid_series.loc[:ts].iloc[-1] if ts <= mid_series.index[-1] else mid_series.iloc[-1]

        # Check proximity to extremes
        near_min = abs(trade["price"] - r_min) <= 3
        near_max = abs(trade["price"] - r_max) <= 3
        is_buy = trade["price"] <= mid_at_ts  # Buying below mid
        is_sell = trade["price"] >= mid_at_ts  # Selling above mid

        if near_min and is_buy:
            extreme_trades.append({
                "timestamp": ts,
                "price": trade["price"],
                "quantity": trade["quantity"],
                "type": "BUY_AT_MIN",
                "running_min": r_min,
                "mid": mid_at_ts,
            })
        elif near_max and is_sell:
            extreme_trades.append({
                "timestamp": ts,
                "price": trade["price"],
                "quantity": trade["quantity"],
                "type": "SELL_AT_MAX",
                "running_max": r_max,
                "mid": mid_at_ts,
            })

    if extreme_trades:
        print(f"\nFound {len(extreme_trades)} trades near daily extremes:")
        for et in extreme_trades[:20]:
            if et["type"] == "BUY_AT_MIN":
                print(f"  t={et['timestamp']:>8} | BUY  @ {et['price']:.0f} "
                      f"(running min={et['running_min']:.0f}, mid={et['mid']:.0f}) "
                      f"qty={et['quantity']}")
            else:
                print(f"  t={et['timestamp']:>8} | SELL @ {et['price']:.0f} "
                      f"(running max={et['running_max']:.0f}, mid={et['mid']:.0f}) "
                      f"qty={et['quantity']}")
        if len(extreme_trades) > 20:
            print(f"  ... and {len(extreme_trades) - 20} more")

        # Check if there's a consistent quantity (Olivia traded exactly 15)
        buy_at_min = [e for e in extreme_trades if e["type"] == "BUY_AT_MIN"]
        sell_at_max = [e for e in extreme_trades if e["type"] == "SELL_AT_MAX"]
        
        if buy_at_min:
            min_qtys = [e["quantity"] for e in buy_at_min]
            print(f"\n  Quantities for BUY_AT_MIN: {set(min_qtys)}")
        if sell_at_max:
            max_qtys = [e["quantity"] for e in sell_at_max]
            print(f"  Quantities for SELL_AT_MAX: {set(max_qtys)}")
    else:
        print(f"\n  No clear Olivia-like pattern detected.")

    # ---- TRADE DIRECTION ANALYSIS ----
    print(f"\n{'='*60}")
    print(f"  TRADE DIRECTION RELATIVE TO MID")
    print(f"{'='*60}")

    buy_below_mid = 0
    sell_above_mid = 0
    for _, trade in tom_trades.iterrows():
        ts = trade["timestamp"]
        closest = tom_prices[tom_prices["timestamp"] <= ts]
        if len(closest) == 0:
            continue
        mid = closest.iloc[-1]["mid_price"]
        if trade["price"] < mid:
            buy_below_mid += 1
        elif trade["price"] > mid:
            sell_above_mid += 1

    total = len(tom_trades)
    print(f"  Trades below mid (likely sells hitting bids): {buy_below_mid} ({100*buy_below_mid/total:.1f}%)")
    print(f"  Trades above mid (likely buys hitting asks):  {sell_above_mid} ({100*sell_above_mid/total:.1f}%)")

    # ---- QUANTITY PATTERN ----
    print(f"\n  Quantity distribution:")
    qty_counts = tom_trades["quantity"].value_counts().sort_index()
    for q, c in qty_counts.items():
        pct = 100 * c / total
        bar = "█" * int(pct / 2)
        print(f"    qty={q}: {c:4d} trades ({pct:5.1f}%) {bar}")

    # ---- CLUSTER ANALYSIS ----
    print(f"\n{'='*60}")
    print(f"  TRADE CLUSTERING")
    print(f"{'='*60}")

    intervals = tom_trades["timestamp"].diff().dropna()
    print(f"  Mean interval: {intervals.mean():.0f} ticks")
    print(f"  Std interval:  {intervals.std():.0f} ticks")
    print(f"  Min interval:  {intervals.min():.0f} ticks")

    # Find clusters (trades happening within 500 ticks of each other)
    cluster_threshold = 500
    clusters = []
    current_cluster = [tom_trades.iloc[0]]
    for i in range(1, len(tom_trades)):
        if tom_trades.iloc[i]["timestamp"] - tom_trades.iloc[i-1]["timestamp"] <= cluster_threshold:
            current_cluster.append(tom_trades.iloc[i])
        else:
            if len(current_cluster) >= 3:
                clusters.append(current_cluster)
            current_cluster = [tom_trades.iloc[i]]
    if len(current_cluster) >= 3:
        clusters.append(current_cluster)

    print(f"\n  Trade clusters (≥3 trades within {cluster_threshold} ticks): {len(clusters)}")
    for i, cl in enumerate(clusters[:5]):
        ts_range = f"t={cl[0]['timestamp']}-{cl[-1]['timestamp']}"
        prices = [t["price"] for t in cl]
        print(f"    Cluster {i+1}: {len(cl)} trades, {ts_range}, "
              f"prices={min(prices):.0f}-{max(prices):.0f}")


def analyze_hidden_taker(trades, prices, product, fair_value=None):
    """
    Check for hidden taker behavior.
    In Prosperity 3, a hidden taker on Macarons would fill orders
    posted at specific prices (int(externalBid + 0.5)).
    
    For the tutorial round, we check if trades happen at prices
    that don't correspond to visible order book levels.
    """
    print(f"\n{'='*60}")
    print(f"  HIDDEN TAKER ANALYSIS: {product}")
    print(f"{'='*60}")

    prod_trades = trades[trades["symbol"] == product].copy()
    prod_prices = prices[prices["product"] == product].copy()

    # For each trade, check if the price matches known order book levels
    anomalous = []
    for _, trade in prod_trades.iterrows():
        ts = trade["timestamp"]
        # Find matching price row
        price_row = prod_prices[prod_prices["timestamp"] == ts]
        if len(price_row) == 0:
            # Find nearest
            closest = prod_prices[prod_prices["timestamp"] <= ts]
            if len(closest) == 0:
                continue
            price_row = closest.iloc[-1:]

        pr = price_row.iloc[0]
        known_levels = set()
        for lvl in [1, 2, 3]:
            bp = pr.get(f"bid_price_{lvl}")
            ap = pr.get(f"ask_price_{lvl}")
            if pd.notna(bp):
                known_levels.add(bp)
            if pd.notna(ap):
                known_levels.add(ap)

        if trade["price"] not in known_levels and len(known_levels) > 0:
            anomalous.append({
                "timestamp": ts,
                "price": trade["price"],
                "quantity": trade["quantity"],
                "known_levels": sorted(known_levels),
                "mid": pr["mid_price"],
            })

    if anomalous:
        print(f"\n  Found {len(anomalous)} trades at NON-ORDER-BOOK prices:")
        for a in anomalous[:15]:
            print(f"    t={a['timestamp']:>8} | price={a['price']:.0f} | "
                  f"qty={a['quantity']} | mid={a['mid']:.0f} | "
                  f"known levels={a['known_levels']}")
        if len(anomalous) > 15:
            print(f"    ... and {len(anomalous) - 15} more")
        print(f"\n  *** These could indicate hidden taker or quote improvement opportunities ***")
    else:
        print(f"\n  All trades occurred at known order book levels. No hidden taker detected.")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python bot_analyzer.py <prices.csv> <trades.csv>")
        sys.exit(1)

    prices_file = sys.argv[1]
    trades_file = sys.argv[2]

    prices, trades = load_data(prices_file, trades_file)

    print(f"Loaded {len(prices)} price rows, {len(trades)} trade rows")

    for product in ["EMERALDS", "TOMATOES"]:
        if product in trades["symbol"].values:
            if product == "EMERALDS":
                analyze_emeralds_trades(trades, prices)
            else:
                analyze_tomatoes_trades(trades, prices)
            analyze_hidden_taker(trades, prices, product)

    print(f"\n{'='*60}")
    print(f"  ANALYSIS COMPLETE")
    print(f"{'='*60}")
    print(f"\nKey things to look for:")
    print(f"  1. Does any bot trade at consistent quantities? (Olivia-like)")
    print(f"  2. Are there trades at non-order-book prices? (hidden taker)")
    print(f"  3. Are there time-based patterns in trading? (periodic bots)")
    print(f"  4. Can we predict which side the next taker will cross?")
