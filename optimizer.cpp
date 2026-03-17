/*
 * IMC Prosperity 4 - C++ Parameter Optimizer
 * ============================================
 * Full-fidelity backtester + grid search in C++.
 * Reads the same CSV files as the Python version.
 *
 * Compile:
 *   g++ -O2 -std=c++17 -o optimizer optimizer.cpp
 *   (or MSVC: cl /O2 /std:c++17 /EHsc optimizer.cpp)
 *
 * Run:
 *   ./optimizer prices_round_0_day_-1.csv trades_round_0_day_-1.csv
 *   ./optimizer prices_round_0_day_-1.csv trades_round_0_day_-1.csv prices_round_0_day_-2.csv trades_round_0_day_-2.csv
 *
 * Output: top parameter combinations ranked by avg PnL + robustness
 */

#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <map>
#include <algorithm>
#include <cmath>
#include <numeric>
#include <chrono>
#include <optional>
#include <iomanip>

// ============================================================
// DATA STRUCTURES
// ============================================================

struct PriceRow {
    int day;
    int timestamp;
    std::string product;
    double bid_price_1, bid_volume_1;
    double bid_price_2, bid_volume_2;
    double bid_price_3, bid_volume_3;
    double ask_price_1, ask_volume_1;
    double ask_price_2, ask_volume_2;
    double ask_price_3, ask_volume_3;
    double mid_price;
    bool has_bp2 = false, has_bp3 = false;
    bool has_ap2 = false, has_ap3 = false;
};

struct TradeRow {
    int timestamp;
    std::string buyer, seller, symbol, currency;
    double price;
    int quantity;
    int day;
};

struct OrderDepth {
    std::map<int, int> buy_orders;   // price -> qty (positive)
    std::map<int, int> sell_orders;  // price -> qty (negative)
};

struct Order {
    std::string symbol;
    int price;
    int quantity; // positive=buy, negative=sell
};

struct Params {
    int em_mm_edge;
    int em_max_inv;
    int tom_mm_edge;
    double tom_ema_alpha;
    double tom_take_threshold;
    int tom_skew_factor;
};

struct BacktestResult {
    double emeralds_pnl;
    double tomatoes_pnl;
    double total_pnl;
    int total_trades;
};

// ============================================================
// CSV PARSING
// ============================================================

static double parseDouble(const std::string& s) {
    if (s.empty()) return 0.0;
    return std::stod(s);
}

static int parseInt(const std::string& s) {
    if (s.empty()) return 0;
    return std::stoi(s);
}

static std::vector<std::string> split(const std::string& line, char delim) {
    std::vector<std::string> tokens;
    std::stringstream ss(line);
    std::string token;
    while (std::getline(ss, token, delim)) {
        tokens.push_back(token);
    }
    return tokens;
}

std::vector<PriceRow> loadPrices(const std::string& filepath) {
    std::vector<PriceRow> rows;
    std::ifstream file(filepath);
    if (!file.is_open()) {
        std::cerr << "Cannot open: " << filepath << std::endl;
        return rows;
    }
    std::string line;
    std::getline(file, line); // skip header

    while (std::getline(file, line)) {
        if (line.empty()) continue;
        auto t = split(line, ';');
        if (t.size() < 16) continue;

        PriceRow r;
        r.day = parseInt(t[0]);
        r.timestamp = parseInt(t[1]);
        r.product = t[2];
        r.bid_price_1 = parseDouble(t[3]);
        r.bid_volume_1 = parseDouble(t[4]);
        r.bid_price_2 = 0; r.bid_volume_2 = 0;
        r.bid_price_3 = 0; r.bid_volume_3 = 0;
        r.ask_price_1 = parseDouble(t[9]);
        r.ask_volume_1 = parseDouble(t[10]);
        r.ask_price_2 = 0; r.ask_volume_2 = 0;
        r.ask_price_3 = 0; r.ask_volume_3 = 0;

        if (!t[5].empty()) { r.bid_price_2 = parseDouble(t[5]); r.bid_volume_2 = parseDouble(t[6]); r.has_bp2 = true; }
        if (!t[7].empty()) { r.bid_price_3 = parseDouble(t[7]); r.bid_volume_3 = parseDouble(t[8]); r.has_bp3 = true; }
        if (!t[11].empty()) { r.ask_price_2 = parseDouble(t[11]); r.ask_volume_2 = parseDouble(t[12]); r.has_ap2 = true; }
        if (!t[13].empty()) { r.ask_price_3 = parseDouble(t[13]); r.ask_volume_3 = parseDouble(t[14]); r.has_ap3 = true; }

        r.mid_price = parseDouble(t[15]);
        rows.push_back(r);
    }
    return rows;
}

std::vector<TradeRow> loadTrades(const std::string& filepath, int day) {
    std::vector<TradeRow> rows;
    std::ifstream file(filepath);
    if (!file.is_open()) {
        std::cerr << "Cannot open: " << filepath << std::endl;
        return rows;
    }
    std::string line;
    std::getline(file, line); // skip header

    while (std::getline(file, line)) {
        if (line.empty()) continue;
        auto t = split(line, ';');
        if (t.size() < 7) continue;

        TradeRow r;
        r.timestamp = parseInt(t[0]);
        r.buyer = t[1];
        r.seller = t[2];
        r.symbol = t[3];
        r.currency = t[4];
        r.price = parseDouble(t[5]);
        r.quantity = parseInt(t[6]);
        r.day = day;
        rows.push_back(r);
    }
    return rows;
}

// ============================================================
// ORDER BOOK BUILDER
// ============================================================

OrderDepth buildOrderDepth(const PriceRow& row) {
    OrderDepth od;
    if (row.bid_price_1 > 0)
        od.buy_orders[(int)row.bid_price_1] = (int)row.bid_volume_1;
    if (row.has_bp2 && row.bid_price_2 > 0)
        od.buy_orders[(int)row.bid_price_2] = (int)row.bid_volume_2;
    if (row.has_bp3 && row.bid_price_3 > 0)
        od.buy_orders[(int)row.bid_price_3] = (int)row.bid_volume_3;

    if (row.ask_price_1 > 0)
        od.sell_orders[(int)row.ask_price_1] = -(int)row.ask_volume_1;
    if (row.has_ap2 && row.ask_price_2 > 0)
        od.sell_orders[(int)row.ask_price_2] = -(int)row.ask_volume_2;
    if (row.has_ap3 && row.ask_price_3 > 0)
        od.sell_orders[(int)row.ask_price_3] = -(int)row.ask_volume_3;

    return od;
}

// ============================================================
// TRADING LOGIC (mirrors trader_v3.py exactly)
// ============================================================

std::vector<Order> tradeEmeralds(const OrderDepth& od, int& position,
                                  const Params& params, int timestamp) {
    std::vector<Order> orders;
    const int fair = 10000;
    const int limit = 50;
    int buy_room = limit - position;
    int sell_room = limit + position;

    // TAKE phase
    for (auto& [ask_p, ask_v] : od.sell_orders) {
        int vol = std::abs(ask_v);
        if (ask_p < fair && buy_room > 0) {
            int qty = std::min(vol, buy_room);
            orders.push_back({"EMERALDS", ask_p, qty});
            buy_room -= qty;
            position += qty;
        } else if (ask_p == fair && buy_room > 0 && position < -10) {
            int qty = std::min({vol, buy_room, std::abs(position)});
            if (qty > 0) {
                orders.push_back({"EMERALDS", ask_p, qty});
                buy_room -= qty;
                position += qty;
            }
        }
    }

    // Iterate buy orders in reverse (highest first)
    for (auto it = od.buy_orders.rbegin(); it != od.buy_orders.rend(); ++it) {
        int bid_p = it->first;
        int vol = it->second;
        if (bid_p > fair && sell_room > 0) {
            int qty = std::min(vol, sell_room);
            orders.push_back({"EMERALDS", bid_p, -qty});
            sell_room -= qty;
            position -= qty;
        } else if (bid_p == fair && sell_room > 0 && position > 10) {
            int qty = std::min({vol, sell_room, position});
            if (qty > 0) {
                orders.push_back({"EMERALDS", bid_p, -qty});
                sell_room -= qty;
                position -= qty;
            }
        }
    }

    buy_room = limit - position;
    sell_room = limit + position;

    // End-of-day flattening
    if (timestamp >= 950000) {
        if (position > 0 && sell_room > 0) {
            orders.push_back({"EMERALDS", fair, -std::min(position, sell_room)});
        } else if (position < 0 && buy_room > 0) {
            orders.push_back({"EMERALDS", fair, std::min(std::abs(position), buy_room)});
        }
        return orders;
    }

    // MAKE phase
    int inv_skew = (limit > 0) ? -std::lround((double)position * 3.0 / limit) : 0;
    int our_bid = 9997 + inv_skew;
    int our_ask = 10003 + inv_skew;
    our_bid = std::min(our_bid, 9999);
    our_ask = std::max(our_ask, 10001);

    // Overbid/undercut
    for (auto& [p, v] : od.buy_orders) {
        if (p > 9992 && p < fair) {
            int candidate = p + 1;
            if (candidate < fair)
                our_bid = std::max(our_bid, candidate);
        }
    }
    for (auto& [p, v] : od.sell_orders) {
        if (p < 10008 && p > fair) {
            int candidate = p - 1;
            if (candidate > fair)
                our_ask = std::min(our_ask, candidate);
        }
    }

    if (buy_room > 0) orders.push_back({"EMERALDS", our_bid, buy_room});
    if (sell_room > 0) orders.push_back({"EMERALDS", our_ask, -sell_room});

    return orders;
}

double wallMid(const OrderDepth& od) {
    if (od.buy_orders.empty() || od.sell_orders.empty()) return -1;

    // Find bid wall (largest volume)
    int bid_wall = od.buy_orders.begin()->first;
    int bid_max_vol = 0;
    for (auto& [p, v] : od.buy_orders) {
        if (v > bid_max_vol) { bid_max_vol = v; bid_wall = p; }
    }

    // Find ask wall (most negative = largest volume)
    int ask_wall = od.sell_orders.begin()->first;
    int ask_max_vol = 0;
    for (auto& [p, v] : od.sell_orders) {
        if (std::abs(v) > ask_max_vol) { ask_max_vol = std::abs(v); ask_wall = p; }
    }

    return (bid_wall + ask_wall) / 2.0;
}

std::vector<Order> tradeTomatoes(const OrderDepth& od, int& position,
                                  double& ema, const Params& params,
                                  int timestamp) {
    std::vector<Order> orders;
    const int limit = 50;

    // Fair value
    double raw_fair = wallMid(od);
    if (raw_fair < 0) raw_fair = (ema > 0) ? ema : 5000.0;

    if (ema <= 0) ema = raw_fair;
    else ema = params.tom_ema_alpha * raw_fair + (1.0 - params.tom_ema_alpha) * ema;

    double fair = ema;
    int fair_int = (int)std::lround(fair);

    int buy_room = limit - position;
    int sell_room = limit + position;

    // TAKE phase
    for (auto& [ask_p, ask_v] : od.sell_orders) {
        if (ask_p < fair - params.tom_take_threshold && buy_room > 0) {
            int vol = std::abs(ask_v);
            int qty = std::min(vol, buy_room);
            orders.push_back({"TOMATOES", ask_p, qty});
            buy_room -= qty;
            position += qty;
        }
    }
    for (auto it = od.buy_orders.rbegin(); it != od.buy_orders.rend(); ++it) {
        int bid_p = it->first;
        int vol = it->second;
        if (bid_p > fair + params.tom_take_threshold && sell_room > 0) {
            int qty = std::min(vol, sell_room);
            orders.push_back({"TOMATOES", bid_p, -qty});
            sell_room -= qty;
            position -= qty;
        }
    }

    buy_room = limit - position;
    sell_room = limit + position;

    // End-of-day flatten
    if (timestamp >= 950000) {
        if (position > 0 && sell_room > 0)
            orders.push_back({"TOMATOES", fair_int - 1, -std::min(position, sell_room)});
        else if (position < 0 && buy_room > 0)
            orders.push_back({"TOMATOES", fair_int + 1, std::min(std::abs(position), buy_room)});
        return orders;
    }

    // MAKE phase
    int best_bid = od.buy_orders.empty() ? fair_int - 7 : od.buy_orders.rbegin()->first;
    int best_ask = od.sell_orders.empty() ? fair_int + 7 : od.sell_orders.begin()->first;
    int spread = best_ask - best_bid;

    double inv_frac = (limit > 0) ? (double)position / limit : 0.0;
    int skew = (int)std::lround(inv_frac * params.tom_skew_factor);

    int our_bid, our_ask;
    if (spread >= 4) {
        our_bid = best_bid + 1;
        our_ask = best_ask - 1;
    } else {
        our_bid = fair_int - 2;
        our_ask = fair_int + 2;
    }

    our_bid -= skew;
    our_ask -= skew;
    our_bid = std::min(our_bid, fair_int - 1);
    our_ask = std::max(our_ask, fair_int + 1);

    // Split quoting
    if (buy_room > 0) {
        int tight = std::max(1, (int)(buy_room * 0.6));
        int wide = buy_room - tight;
        orders.push_back({"TOMATOES", our_bid, tight});
        if (wide > 0) orders.push_back({"TOMATOES", our_bid - 2, wide});
    }
    if (sell_room > 0) {
        int tight = std::max(1, (int)(sell_room * 0.6));
        int wide = sell_room - tight;
        orders.push_back({"TOMATOES", our_ask, -tight});
        if (wide > 0) orders.push_back({"TOMATOES", our_ask + 2, -wide});
    }

    return orders;
}

// ============================================================
// ORDER MATCHING
// ============================================================

struct Fill {
    int price;
    int quantity; // positive=bought, negative=sold
};

std::vector<Fill> matchOrders(const std::vector<Order>& orders,
                               OrderDepth od, // copy intentional
                               int position, int limit) {
    std::vector<Fill> fills;
    int pos = position;

    for (auto& order : orders) {
        if (order.quantity > 0) { // BUY
            int max_buy = limit - pos;
            if (max_buy <= 0) continue;
            int remaining = std::min(order.quantity, max_buy);

            for (auto it = od.sell_orders.begin(); it != od.sell_orders.end() && remaining > 0;) {
                int ask_p = it->first;
                if (order.price >= ask_p) {
                    int available = std::abs(it->second);
                    int fill_qty = std::min(remaining, available);
                    if (fill_qty > 0) {
                        fills.push_back({ask_p, fill_qty});
                        pos += fill_qty;
                        remaining -= fill_qty;
                        it->second += fill_qty;
                        if (it->second == 0) it = od.sell_orders.erase(it);
                        else ++it;
                    } else ++it;
                } else break; // sorted ascending, no more matches
            }
        } else if (order.quantity < 0) { // SELL
            int max_sell = limit + pos;
            if (max_sell <= 0) continue;
            int remaining = std::min(std::abs(order.quantity), max_sell);

            for (auto it = od.buy_orders.rbegin(); it != od.buy_orders.rend() && remaining > 0;) {
                int bid_p = it->first;
                if (order.price <= bid_p) {
                    int available = it->second;
                    int fill_qty = std::min(remaining, available);
                    if (fill_qty > 0) {
                        fills.push_back({bid_p, -fill_qty});
                        pos -= fill_qty;
                        remaining -= fill_qty;
                        it->second -= fill_qty;
                        if (it->second == 0) {
                            od.buy_orders.erase(std::next(it).base());
                            it = od.buy_orders.rbegin();
                        } else ++it;
                    } else ++it;
                } else break;
            }
        }
    }
    return fills;
}

// ============================================================
// FULL BACKTEST
// ============================================================

BacktestResult runBacktest(const std::vector<PriceRow>& prices,
                           const std::vector<TradeRow>& trades,
                           const Params& params) {
    // Group prices by (timestamp, product)
    std::map<int, std::vector<const PriceRow*>> pricesByTs;
    for (auto& row : prices)
        pricesByTs[row.timestamp].push_back(&row);

    // Collect unique sorted timestamps
    std::vector<int> timestamps;
    for (auto& [ts, _] : pricesByTs)
        timestamps.push_back(ts);
    std::sort(timestamps.begin(), timestamps.end());

    int em_pos = 0, tom_pos = 0;
    double em_cash = 0.0, tom_cash = 0.0;
    double tom_ema = 0.0;
    int total_trades = 0;

    for (int ts : timestamps) {
        auto& rows = pricesByTs[ts];

        for (auto* row : rows) {
            OrderDepth od = buildOrderDepth(*row);

            if (row->product == "EMERALDS") {
                int pos_before = em_pos;
                auto orders = tradeEmeralds(od, em_pos, params, ts);
                // Reset position for matching (tradeEmeralds modifies it for logic)
                em_pos = pos_before;

                OrderDepth od_match = buildOrderDepth(*row);
                auto fills = matchOrders(orders, od_match, em_pos, 50);

                for (auto& f : fills) {
                    if (f.quantity > 0) {
                        em_cash -= f.price * f.quantity;
                        em_pos += f.quantity;
                    } else {
                        em_cash += f.price * std::abs(f.quantity);
                        em_pos -= std::abs(f.quantity);
                    }
                    total_trades++;
                }
            }
            else if (row->product == "TOMATOES") {
                int pos_before = tom_pos;
                double ema_before = tom_ema;
                auto orders = tradeTomatoes(od, tom_pos, tom_ema, params, ts);
                // Reset for matching
                tom_pos = pos_before;
                tom_ema = ema_before;
                // Re-run EMA update only
                double raw = wallMid(od);
                if (raw < 0) raw = (tom_ema > 0) ? tom_ema : 5000.0;
                if (tom_ema <= 0) tom_ema = raw;
                else tom_ema = params.tom_ema_alpha * raw + (1.0 - params.tom_ema_alpha) * tom_ema;

                OrderDepth od_match = buildOrderDepth(*row);
                auto fills = matchOrders(orders, od_match, tom_pos, 50);

                for (auto& f : fills) {
                    if (f.quantity > 0) {
                        tom_cash -= f.price * f.quantity;
                        tom_pos += f.quantity;
                    } else {
                        tom_cash += f.price * std::abs(f.quantity);
                        tom_pos -= std::abs(f.quantity);
                    }
                    total_trades++;
                }
            }
        }
    }

    // Final PnL using last mid prices
    double em_mid = 10000.0, tom_mid = 5000.0;
    for (auto it = prices.rbegin(); it != prices.rend(); ++it) {
        if (it->product == "EMERALDS") { em_mid = it->mid_price; break; }
    }
    for (auto it = prices.rbegin(); it != prices.rend(); ++it) {
        if (it->product == "TOMATOES") { tom_mid = it->mid_price; break; }
    }

    double em_pnl = em_cash + em_pos * em_mid;
    double tom_pnl = tom_cash + tom_pos * tom_mid;

    return {em_pnl, tom_pnl, em_pnl + tom_pnl, total_trades};
}

// ============================================================
// MAIN - GRID SEARCH
// ============================================================

int main(int argc, char* argv[]) {
    if (argc < 3 || argc % 2 != 1) {
        std::cerr << "Usage: optimizer <prices1.csv> <trades1.csv> [<prices2.csv> <trades2.csv> ...]" << std::endl;
        return 1;
    }

    // Load all day data
    struct DayData {
        std::vector<PriceRow> prices;
        std::vector<TradeRow> trades;
        std::string label;
    };
    std::vector<DayData> days;

    for (int i = 1; i < argc; i += 2) {
        DayData d;
        d.label = std::string(argv[i]);
        d.prices = loadPrices(argv[i]);
        int day_num = (d.label.find("day_-2") != std::string::npos) ? -2 : -1;
        d.trades = loadTrades(argv[i + 1], day_num);
        std::cout << "Loaded: " << d.prices.size() << " prices, "
                  << d.trades.size() << " trades from " << d.label << std::endl;
        days.push_back(std::move(d));
    }

    // Parameter grid
    std::vector<int> em_mm_edges = {1, 2, 3, 4, 5};
    std::vector<int> em_max_invs = {15, 20, 30, 40};
    std::vector<int> tom_mm_edges = {1, 2, 3, 4};
    std::vector<double> tom_ema_alphas = {0.2, 0.3, 0.4, 0.5, 0.6};
    std::vector<double> tom_take_thresholds = {0.0, 0.5, 1.0, 1.5};
    std::vector<int> tom_skew_factors = {2, 3, 4, 5, 6};

    int total_combos = em_mm_edges.size() * em_max_invs.size() *
                       tom_mm_edges.size() * tom_ema_alphas.size() *
                       tom_take_thresholds.size() * tom_skew_factors.size();

    std::cout << "\nTotal parameter combinations: " << total_combos << std::endl;
    std::cout << "Days to test: " << days.size() << std::endl;
    std::cout << "Starting optimization...\n" << std::endl;

    struct Result {
        Params params;
        double avg_pnl;
        double min_pnl;
        std::vector<double> day_pnls;
        double em_avg, tom_avg;
    };

    std::vector<Result> results;
    double best_avg = -1e18;
    Params best_params;
    int count = 0;

    auto start_time = std::chrono::high_resolution_clock::now();

    for (int em_edge : em_mm_edges)
    for (int em_inv : em_max_invs)
    for (int tom_edge : tom_mm_edges)
    for (double tom_alpha : tom_ema_alphas)
    for (double tom_thresh : tom_take_thresholds)
    for (int tom_skew : tom_skew_factors) {
        Params p = {em_edge, em_inv, tom_edge, tom_alpha, tom_thresh, tom_skew};

        Result r;
        r.params = p;
        r.em_avg = 0;
        r.tom_avg = 0;

        for (auto& day : days) {
            auto bt = runBacktest(day.prices, day.trades, p);
            r.day_pnls.push_back(bt.total_pnl);
            r.em_avg += bt.emeralds_pnl;
            r.tom_avg += bt.tomatoes_pnl;
        }

        r.em_avg /= days.size();
        r.tom_avg /= days.size();
        r.avg_pnl = std::accumulate(r.day_pnls.begin(), r.day_pnls.end(), 0.0) / r.day_pnls.size();
        r.min_pnl = *std::min_element(r.day_pnls.begin(), r.day_pnls.end());

        results.push_back(r);
        count++;

        if (r.avg_pnl > best_avg) {
            best_avg = r.avg_pnl;
            best_params = p;
        }

        if (count % 200 == 0 || count == 1) {
            auto now = std::chrono::high_resolution_clock::now();
            double elapsed = std::chrono::duration<double>(now - start_time).count();
            double rate = count / elapsed;
            double remaining = (total_combos - count) / rate;
            std::cout << "  [" << count << "/" << total_combos << "] "
                      << "Best avg: " << std::fixed << std::setprecision(0) << best_avg
                      << " | " << elapsed << "s elapsed, ~" << remaining << "s remaining"
                      << std::endl;
        }
    }

    auto end_time = std::chrono::high_resolution_clock::now();
    double total_elapsed = std::chrono::duration<double>(end_time - start_time).count();

    // Sort by avg PnL
    std::sort(results.begin(), results.end(),
              [](const Result& a, const Result& b) { return a.avg_pnl > b.avg_pnl; });

    // Print top 25
    std::cout << "\n" << std::string(90, '=') << std::endl;
    std::cout << "  TOP 25 BY AVERAGE PnL (completed in " << std::fixed
              << std::setprecision(1) << total_elapsed << "s)" << std::endl;
    std::cout << std::string(90, '=') << std::endl;

    for (int i = 0; i < std::min(25, (int)results.size()); i++) {
        auto& r = results[i];
        std::cout << "\n  #" << (i+1)
                  << " | Avg: " << std::setprecision(0) << r.avg_pnl
                  << " | Min: " << r.min_pnl
                  << " | EM_avg: " << r.em_avg
                  << " | TOM_avg: " << r.tom_avg
                  << " | Days: [";
        for (int j = 0; j < (int)r.day_pnls.size(); j++) {
            if (j > 0) std::cout << ", ";
            std::cout << r.day_pnls[j];
        }
        std::cout << "]" << std::endl;
        std::cout << "       em_edge=" << r.params.em_mm_edge
                  << ", em_inv=" << r.params.em_max_inv
                  << ", tom_edge=" << r.params.tom_mm_edge
                  << ", tom_alpha=" << r.params.tom_ema_alpha
                  << ", tom_thresh=" << r.params.tom_take_threshold
                  << ", tom_skew=" << r.params.tom_skew_factor
                  << std::endl;
    }

    // Sort by min PnL (robustness)
    std::sort(results.begin(), results.end(),
              [](const Result& a, const Result& b) { return a.min_pnl > b.min_pnl; });

    std::cout << "\n" << std::string(90, '=') << std::endl;
    std::cout << "  TOP 10 MOST ROBUST (highest worst-day PnL)" << std::endl;
    std::cout << std::string(90, '=') << std::endl;

    for (int i = 0; i < std::min(10, (int)results.size()); i++) {
        auto& r = results[i];
        std::cout << "\n  #" << (i+1)
                  << " | Min: " << r.min_pnl
                  << " | Avg: " << r.avg_pnl
                  << " | Days: [";
        for (int j = 0; j < (int)r.day_pnls.size(); j++) {
            if (j > 0) std::cout << ", ";
            std::cout << r.day_pnls[j];
        }
        std::cout << "]" << std::endl;
        std::cout << "       em_edge=" << r.params.em_mm_edge
                  << ", em_inv=" << r.params.em_max_inv
                  << ", tom_edge=" << r.params.tom_mm_edge
                  << ", tom_alpha=" << r.params.tom_ema_alpha
                  << ", tom_thresh=" << r.params.tom_take_threshold
                  << ", tom_skew=" << r.params.tom_skew_factor
                  << std::endl;
    }

    // Save CSV
    std::ofstream csv("optimization_results.csv");
    if (csv.is_open()) {
        csv << "em_mm_edge,em_max_inv,tom_mm_edge,tom_ema_alpha,tom_take_threshold,tom_skew_factor,avg_pnl,min_pnl,em_avg,tom_avg";
        for (int j = 0; j < (int)days.size(); j++) csv << ",day_" << j << "_pnl";
        csv << "\n";

        // Re-sort by avg for CSV
        std::sort(results.begin(), results.end(),
                  [](const Result& a, const Result& b) { return a.avg_pnl > b.avg_pnl; });

        for (auto& r : results) {
            csv << r.params.em_mm_edge << ","
                << r.params.em_max_inv << ","
                << r.params.tom_mm_edge << ","
                << r.params.tom_ema_alpha << ","
                << r.params.tom_take_threshold << ","
                << r.params.tom_skew_factor << ","
                << r.avg_pnl << ","
                << r.min_pnl << ","
                << r.em_avg << ","
                << r.tom_avg;
            for (auto dp : r.day_pnls) csv << "," << dp;
            csv << "\n";
        }
        std::cout << "\nSaved: optimization_results.csv" << std::endl;
    }

    return 0;
}