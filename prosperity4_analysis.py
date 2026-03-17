"""
IMC Prosperity 4 - Tutorial Round Data Analysis
================================================
Analyzes prices and trades CSVs for TOMATOES and EMERALDS.

Usage:
    python prosperity4_analysis.py

Expects these files in the same directory (or adjust PATHS below):
    - prices_round_0_day_-1.csv
    - prices_round_0_day_-2.csv
    - trades_round_0_day_-1.csv
    - trades_round_0_day_-2.csv

Outputs: plots and statistics to console.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from collections import defaultdict
import os

# ============================================================
# CONFIG - adjust paths if needed
# ============================================================
DATA_DIR = "."  # current directory
PRICE_FILES = [
    os.path.join(DATA_DIR, "prices_round_0_day_-2.csv"),
    os.path.join(DATA_DIR, "prices_round_0_day_-1.csv"),
]
TRADE_FILES = [
    os.path.join(DATA_DIR, "trades_round_0_day_-2.csv"),
    os.path.join(DATA_DIR, "trades_round_0_day_-1.csv"),
]


def load_prices(files):
    """Load and combine price CSV files."""
    dfs = []
    for f in files:
        df = pd.read_csv(f, sep=";")
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)


def load_trades(files):
    """Load and combine trade CSV files."""
    dfs = []
    for f in files:
        df = pd.read_csv(f, sep=";")
        # Add day column from filename
        if "day_-2" in f:
            df["day"] = -2
        elif "day_-1" in f:
            df["day"] = -1
        else:
            df["day"] = 0
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)


def analyze_product_prices(prices_df, product_name):
    """Detailed analysis of a single product's price behavior."""
    prod = prices_df[prices_df["product"] == product_name].copy()
    prod = prod.sort_values(["day", "timestamp"]).reset_index(drop=True)

    print(f"\n{'='*60}")
    print(f"  PRICE ANALYSIS: {product_name}")
    print(f"{'='*60}")

    # Basic stats
    print(f"\nMid-price statistics:")
    print(f"  Mean:   {prod['mid_price'].mean():.2f}")
    print(f"  Std:    {prod['mid_price'].std():.4f}")
    print(f"  Min:    {prod['mid_price'].min():.2f}")
    print(f"  Max:    {prod['mid_price'].max():.2f}")
    print(f"  Range:  {prod['mid_price'].max() - prod['mid_price'].min():.2f}")
    print(f"  Count:  {len(prod)}")

    # Bid-Ask Spread Analysis
    prod["spread_1"] = prod["ask_price_1"] - prod["bid_price_1"]
    print(f"\nBid-Ask Spread (Level 1):")
    print(f"  Mean:   {prod['spread_1'].mean():.2f}")
    print(f"  Std:    {prod['spread_1'].std():.4f}")
    print(f"  Min:    {prod['spread_1'].min():.2f}")
    print(f"  Max:    {prod['spread_1'].max():.2f}")

    # Wall analysis - find the most common bid/ask levels
    print(f"\nBid Price Level 1 (best bid) distribution:")
    bid1_counts = prod["bid_price_1"].value_counts().head(10)
    for price, count in bid1_counts.items():
        print(f"  {price}: {count} times ({100*count/len(prod):.1f}%)")

    print(f"\nAsk Price Level 1 (best ask) distribution:")
    ask1_counts = prod["ask_price_1"].value_counts().head(10)
    for price, count in ask1_counts.items():
        print(f"  {price}: {count} times ({100*count/len(prod):.1f}%)")

    # Bid wall (level 2) analysis
    if "bid_price_2" in prod.columns:
        print(f"\nBid Price Level 2 (wall bid) distribution:")
        bid2_counts = prod["bid_price_2"].dropna().value_counts().head(10)
        for price, count in bid2_counts.items():
            print(f"  {price}: {count} times")

    if "ask_price_2" in prod.columns:
        print(f"\nAsk Price Level 2 (wall ask) distribution:")
        ask2_counts = prod["ask_price_2"].dropna().value_counts().head(10)
        for price, count in ask2_counts.items():
            print(f"  {price}: {count} times")

    # Volume analysis
    print(f"\nBid Volume Level 1 stats: mean={prod['bid_volume_1'].mean():.1f}, "
          f"std={prod['bid_volume_1'].std():.1f}")
    print(f"Ask Volume Level 1 stats: mean={prod['ask_volume_1'].mean():.1f}, "
          f"std={prod['ask_volume_1'].std():.1f}")

    # Return analysis
    prod["returns"] = prod["mid_price"].diff()
    prod["pct_returns"] = prod["mid_price"].pct_change()

    valid_returns = prod["returns"].dropna()
    print(f"\nReturn (diff) statistics:")
    print(f"  Mean:   {valid_returns.mean():.6f}")
    print(f"  Std:    {valid_returns.std():.4f}")
    print(f"  Skew:   {valid_returns.skew():.4f}")
    print(f"  Kurt:   {valid_returns.kurtosis():.4f}")

    # Autocorrelation
    print(f"\nAutocorrelation of returns:")
    for lag in [1, 2, 3, 5, 10, 20, 50]:
        if len(valid_returns) > lag:
            ac = valid_returns.autocorr(lag=lag)
            print(f"  Lag {lag:3d}: {ac:.4f}")

    # Wall Mid calculation
    # The wall mid is the average of the bid wall and ask wall
    # Typically the level 2 prices (largest volume levels)
    if prod["bid_price_2"].notna().any():
        prod["wall_mid"] = (prod["bid_price_2"].fillna(prod["bid_price_1"]) +
                            prod["ask_price_2"].fillna(prod["ask_price_1"])) / 2
        print(f"\nWall Mid statistics:")
        print(f"  Mean:   {prod['wall_mid'].mean():.2f}")
        print(f"  Std:    {prod['wall_mid'].std():.4f}")

    return prod


def analyze_trades(trades_df, product_name, prices_df=None):
    """Analyze trade patterns for a product."""
    trades = trades_df[trades_df["symbol"] == product_name].copy()

    print(f"\n{'='*60}")
    print(f"  TRADE ANALYSIS: {product_name}")
    print(f"{'='*60}")

    print(f"\nTotal trades: {len(trades)}")
    print(f"Total volume: {trades['quantity'].sum()}")
    print(f"Avg trade size: {trades['quantity'].mean():.1f}")

    # Price distribution of trades
    print(f"\nTrade price statistics:")
    print(f"  Mean:  {trades['price'].mean():.2f}")
    print(f"  Std:   {trades['price'].std():.2f}")
    print(f"  Min:   {trades['price'].min():.2f}")
    print(f"  Max:   {trades['price'].max():.2f}")

    # Trade size distribution
    print(f"\nTrade quantity distribution:")
    qty_counts = trades["quantity"].value_counts().sort_index()
    for qty, count in qty_counts.items():
        print(f"  Size {qty}: {count} trades ({100*count/len(trades):.1f}%)")

    # Buyer/seller analysis
    print(f"\nBuyer distribution:")
    buyer_counts = trades["buyer"].fillna("ANONYMOUS").value_counts()
    for buyer, count in buyer_counts.items():
        print(f"  {buyer}: {count} trades")

    print(f"\nSeller distribution:")
    seller_counts = trades["seller"].fillna("ANONYMOUS").value_counts()
    for seller, count in seller_counts.items():
        print(f"  {seller}: {count} trades")

    # Inter-trade timing
    for day_val in trades["day"].unique():
        day_trades = trades[trades["day"] == day_val]
        intervals = day_trades["timestamp"].diff().dropna()
        if len(intervals) > 0:
            print(f"\nDay {day_val} inter-trade intervals:")
            print(f"  Mean: {intervals.mean():.0f} ticks")
            print(f"  Min:  {intervals.min():.0f} ticks")
            print(f"  Max:  {intervals.max():.0f} ticks")

    # Trade direction analysis (relative to mid price)
    if prices_df is not None:
        # Merge with nearest price timestamp
        merged_trades = []
        for _, trade in trades.iterrows():
            day_prices = prices_df[
                (prices_df["product"] == product_name) &
                (prices_df["day"] == trade["day"])
            ]
            # Find closest timestamp
            if len(day_prices) > 0:
                closest_idx = (day_prices["timestamp"] - trade["timestamp"]).abs().idxmin()
                mid = day_prices.loc[closest_idx, "mid_price"]
                trade_direction = "BUY" if trade["price"] > mid else "SELL" if trade["price"] < mid else "AT_MID"
                merged_trades.append({
                    "timestamp": trade["timestamp"],
                    "price": trade["price"],
                    "quantity": trade["quantity"],
                    "mid_price": mid,
                    "edge": trade["price"] - mid,
                    "direction": trade_direction,
                    "day": trade["day"],
                })

        if merged_trades:
            mt_df = pd.DataFrame(merged_trades)
            print(f"\nTrade direction relative to mid-price:")
            dir_counts = mt_df["direction"].value_counts()
            for d, c in dir_counts.items():
                print(f"  {d}: {c} trades")
            print(f"\nEdge (trade_price - mid_price) statistics:")
            print(f"  Mean: {mt_df['edge'].mean():.2f}")
            print(f"  Std:  {mt_df['edge'].std():.2f}")
            print(f"  BUY avg edge:  {mt_df[mt_df['edge'] > 0]['edge'].mean():.2f}")
            print(f"  SELL avg edge: {mt_df[mt_df['edge'] < 0]['edge'].mean():.2f}")

    return trades


def plot_prices(prices_df, product_name, day):
    """Plot order book and mid-price for a product on a given day."""
    prod = prices_df[
        (prices_df["product"] == product_name) &
        (prices_df["day"] == day)
    ].copy().sort_values("timestamp")

    fig, axes = plt.subplots(3, 1, figsize=(16, 12), sharex=True)
    fig.suptitle(f"{product_name} - Day {day}", fontsize=14, fontweight="bold")

    # Plot 1: Price levels
    ax = axes[0]
    ax.plot(prod["timestamp"], prod["mid_price"], "k-", linewidth=1, label="Mid Price", alpha=0.8)
    ax.plot(prod["timestamp"], prod["bid_price_1"], "b-", linewidth=0.5, label="Best Bid", alpha=0.6)
    ax.plot(prod["timestamp"], prod["ask_price_1"], "r-", linewidth=0.5, label="Best Ask", alpha=0.6)
    if prod["bid_price_2"].notna().any():
        ax.plot(prod["timestamp"], prod["bid_price_2"], "b--", linewidth=0.5, label="Bid L2", alpha=0.4)
        ax.plot(prod["timestamp"], prod["ask_price_2"], "r--", linewidth=0.5, label="Ask L2", alpha=0.4)
    ax.set_ylabel("Price")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, alpha=0.3)
    ax.set_title("Order Book Levels")

    # Plot 2: Spread
    ax = axes[1]
    spread = prod["ask_price_1"] - prod["bid_price_1"]
    ax.plot(prod["timestamp"], spread, "g-", linewidth=0.7)
    ax.set_ylabel("Spread")
    ax.set_title("Bid-Ask Spread (Level 1)")
    ax.grid(True, alpha=0.3)

    # Plot 3: Volume at best levels
    ax = axes[2]
    ax.bar(prod["timestamp"], prod["bid_volume_1"], width=80, color="blue", alpha=0.5, label="Bid Vol L1")
    ax.bar(prod["timestamp"], -prod["ask_volume_1"], width=80, color="red", alpha=0.5, label="Ask Vol L1")
    ax.set_ylabel("Volume")
    ax.set_xlabel("Timestamp")
    ax.set_title("Volume at Best Bid/Ask")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(f"{product_name}_day{day}_analysis.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {product_name}_day{day}_analysis.png")


def plot_trades_overlay(prices_df, trades_df, product_name, day):
    """Plot trades overlaid on price data."""
    prod = prices_df[
        (prices_df["product"] == product_name) &
        (prices_df["day"] == day)
    ].copy().sort_values("timestamp")

    trades = trades_df[
        (trades_df["symbol"] == product_name) &
        (trades_df["day"] == day)
    ].copy()

    fig, ax = plt.subplots(figsize=(16, 6))
    ax.set_title(f"{product_name} - Day {day}: Prices + Trades", fontsize=12, fontweight="bold")

    # Price bands
    ax.fill_between(prod["timestamp"], prod["bid_price_1"], prod["ask_price_1"],
                     alpha=0.15, color="gray", label="Bid-Ask Band")
    ax.plot(prod["timestamp"], prod["mid_price"], "k-", linewidth=0.8, label="Mid Price")

    # Trades
    if len(trades) > 0:
        ax.scatter(trades["timestamp"], trades["price"],
                   s=trades["quantity"] * 15, c="orange", edgecolors="black",
                   linewidth=0.5, zorder=5, label="Trades (size=qty)", alpha=0.8)

    ax.set_xlabel("Timestamp")
    ax.set_ylabel("Price")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(f"{product_name}_day{day}_trades.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {product_name}_day{day}_trades.png")


def plot_autocorrelation(prices_df, product_name):
    """Plot autocorrelation of returns."""
    prod = prices_df[prices_df["product"] == product_name].copy()
    prod = prod.sort_values(["day", "timestamp"]).reset_index(drop=True)
    returns = prod["mid_price"].diff().dropna()

    max_lag = min(50, len(returns) // 4)
    lags = range(1, max_lag + 1)
    autocorrs = [returns.autocorr(lag=lag) for lag in lags]

    # Confidence interval (95%) for white noise
    n = len(returns)
    ci = 1.96 / np.sqrt(n)

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.bar(lags, autocorrs, color="steelblue", alpha=0.7)
    ax.axhline(y=ci, color="red", linestyle="--", linewidth=0.8, label=f"95% CI (±{ci:.4f})")
    ax.axhline(y=-ci, color="red", linestyle="--", linewidth=0.8)
    ax.axhline(y=0, color="black", linewidth=0.5)
    ax.set_xlabel("Lag")
    ax.set_ylabel("Autocorrelation")
    ax.set_title(f"{product_name} - Return Autocorrelation")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(f"{product_name}_autocorrelation.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {product_name}_autocorrelation.png")


def plot_return_distribution(prices_df, product_name):
    """Plot return distribution with normal overlay."""
    prod = prices_df[prices_df["product"] == product_name].copy()
    prod = prod.sort_values(["day", "timestamp"]).reset_index(drop=True)
    returns = prod["mid_price"].diff().dropna()

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Histogram
    ax = axes[0]
    ax.hist(returns, bins=50, density=True, alpha=0.7, color="steelblue", edgecolor="black", linewidth=0.5)
    # Normal overlay
    x = np.linspace(returns.min(), returns.max(), 100)
    from scipy.stats import norm
    ax.plot(x, norm.pdf(x, returns.mean(), returns.std()), "r-", linewidth=2, label="Normal fit")
    ax.set_title(f"{product_name} - Return Distribution")
    ax.set_xlabel("Return (mid_price diff)")
    ax.set_ylabel("Density")
    ax.legend()
    ax.grid(True, alpha=0.3)

    # QQ plot
    ax = axes[1]
    from scipy.stats import probplot
    probplot(returns, dist="norm", plot=ax)
    ax.set_title(f"{product_name} - QQ Plot")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(f"{product_name}_returns_dist.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {product_name}_returns_dist.png")


# ============================================================
# MAIN EXECUTION
# ============================================================
if __name__ == "__main__":
    print("IMC Prosperity 4 - Tutorial Round Analysis")
    print("=" * 60)

    # Load data
    print("\nLoading data...")
    prices = load_prices(PRICE_FILES)
    trades = load_trades(TRADE_FILES)
    print(f"  Prices: {len(prices)} rows")
    print(f"  Trades: {len(trades)} rows")
    print(f"  Products: {prices['product'].unique().tolist()}")
    print(f"  Days: {sorted(prices['day'].unique().tolist())}")

    # Analyze each product
    for product in ["EMERALDS", "TOMATOES"]:
        prod_prices = analyze_product_prices(prices, product)
        prod_trades = analyze_trades(trades, product, prices)

    # Generate plots
    print("\n" + "=" * 60)
    print("  GENERATING PLOTS")
    print("=" * 60)

    for product in ["EMERALDS", "TOMATOES"]:
        for day in sorted(prices["day"].unique()):
            plot_prices(prices, product, day)
            plot_trades_overlay(prices, trades, product, day)
        plot_autocorrelation(prices, product)

    # Return distribution (requires scipy)
    try:
        for product in ["EMERALDS", "TOMATOES"]:
            plot_return_distribution(prices, product)
    except ImportError:
        print("  scipy not installed — skipping return distribution plots")
        print("  Install with: pip install scipy")

    print("\n" + "=" * 60)
    print("  STRATEGIC SUMMARY")
    print("=" * 60)

    # Quick strategic assessment
    em = prices[prices["product"] == "EMERALDS"]
    tom = prices[prices["product"] == "TOMATOES"]

    em_std = em["mid_price"].std()
    tom_std = tom["mid_price"].std()

    print(f"\nEMERALDS mid-price std: {em_std:.4f}")
    print(f"TOMATOES mid-price std: {tom_std:.4f}")

    if em_std < 1.0:
        print("\n>>> EMERALDS is a FIXED-PRICE product (~10,000)")
        print("    Strategy: Pure market making around 10,000")
        print("    - Take anything below 10,000 (buy) or above 10,000 (sell)")
        print("    - Post passive quotes that overbid best bid / undercut best ask")
        print("    - Flatten inventory at 10,000")

    if tom_std > 1.0:
        print(f"\n>>> TOMATOES is a MOVING-PRICE product (std={tom_std:.2f})")
        print("    Strategy: Dynamic market making around Wall Mid")
        print("    - Estimate fair value = (bid_wall + ask_wall) / 2")
        print("    - Take mispriced orders")
        print("    - Quote around fair value with inventory skew")

    print("\nAnalysis complete! Check generated PNG files.")
