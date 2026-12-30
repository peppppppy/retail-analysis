from pathlib import Path
from typing import Any, Dict

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker


class RetailVisualizer:
    def __init__(self, config: Dict[str, Any]):
        self.plots_dir = Path(config["output_dir"]) / "plots"
        self.plots_dir.mkdir(parents=True, exist_ok=True)
        self.top_n: int = config["filter"]["top_n"]
        self.min_tx_count: int = config["filter"]["min_transaction_count"]

        plt.rcParams["figure.autolayout"] = True
        plt.rcParams["axes.grid"] = True
        plt.rcParams["grid.alpha"] = 0.3

    def generate_all_plots(self, analysis: Dict[str, Any]) -> None:
        self.plot_monthly_revenue(analysis["monthly"])
        self.plot_top_products_revenue(analysis["products"]["top_revenue"])
        self.plot_top_countries(analysis["countries"])
        self.plot_top_return_rates(analysis["products"]["top_return_rate"])

    def plot_monthly_revenue(self, monthly_data: list) -> None:
        """Plot 1: Monthly valid sales revenue trend."""
        months = [m["month"] for m in monthly_data]
        revenues = [m["revenue"] / 1000.0 for m in monthly_data]  # Unit: thousands of GBP

        fig, ax = plt.subplots(figsize=(11, 5.5))
        ax.plot(months, revenues, marker="o", linewidth=2.2, color="#1f77b4", label="Monthly Gross Revenue")

        for x, y in zip(months, revenues):
            ax.annotate(f"£{y:,.0f}k", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)

        ax.set_title("Monthly Valid Sales Revenue Trend (GBP)", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Month (YYYY-MM)", fontsize=10.5)
        ax.set_ylabel("Revenue (£ Thousands)", fontsize=10.5)
        ax.yaxis.set_major_formatter(ticker.StrMethodFormatter("£{x:,.0f}k"))
        plt.xticks(rotation=45)

        fig.savefig(self.plots_dir / "01_monthly_revenue_trend.png", dpi=300)
        plt.close(fig)

    def plot_top_products_revenue(self, top_products: list) -> None:
        """Plot 2: Top-N products by gross revenue."""
        items = list(reversed(top_products))  # Reverse so the highest bar appears at the top
        labels = [f"{p['stock_code']} - {p['description'][:26]}" for p in items]
        revenues = [p["revenue"] / 1000.0 for p in items]

        fig, ax = plt.subplots(figsize=(11, 6))
        bars = ax.barh(labels, revenues, color="#2ca02c", height=0.65)

        for bar in bars:
            w = bar.get_width()
            ax.annotate(
                f" £{w:,.1f}k",
                xy=(w, bar.get_y() + bar.get_height() / 2),
                va="center", ha="left", fontsize=8.5
            )

        ax.set_title(f"Top {self.top_n} Products by Gross Revenue", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Gross Revenue (£ Thousands)", fontsize=10.5)
        ax.set_xlim(0, max(revenues) * 1.15 if revenues else 1)
        ax.xaxis.set_major_formatter(ticker.StrMethodFormatter("£{x:,.0f}k"))

        fig.savefig(self.plots_dir / "02_top_products_revenue.png", dpi=300)
        plt.close(fig)

    def plot_top_countries(self, countries: list) -> None:
        """Plot 3: Top-N countries by revenue (includes a Non-UK subplot for international clarity)."""
        top_all = countries[: self.top_n]
        non_uk = [c for c in countries if c["country"] != "United Kingdom"][: self.top_n]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8))

        # Subplot 1: Including UK
        c1 = list(reversed(top_all))
        ax1.barh([x["country"] for x in c1], [x["revenue"] / 1000.0 for x in c1], color="#4c72b0")
        ax1.set_title(f"Top {self.top_n} Countries (Including UK)", fontsize=11.5, fontweight="bold")
        ax1.set_xlabel("Revenue (£ Thousands)")
        ax1.xaxis.set_major_formatter(ticker.StrMethodFormatter("£{x:,.0f}k"))

        # Subplot 2: Excluding UK to compare other international markets
        c2 = list(reversed(non_uk))
        ax2.barh([x["country"] for x in c2], [x["revenue"] / 1000.0 for x in c2], color="#dd8452")
        ax2.set_title(f"Top {self.top_n} International Markets (Excluding UK)", fontsize=11.5, fontweight="bold")
        ax2.set_xlabel("Revenue (£ Thousands)")
        ax2.xaxis.set_major_formatter(ticker.StrMethodFormatter("£{x:,.0f}k"))

        fig.suptitle("Valid Sales Revenue by Country", fontsize=13.5, fontweight="bold")
        fig.savefig(self.plots_dir / "03_top_countries_revenue.png", dpi=300)
        plt.close(fig)

    def plot_top_return_rates(self, top_returns: list) -> None:
        """Plot 4: Top-N products by return rate (filtered by minimum transaction count)."""
        items = list(reversed(top_returns))
        labels = [f"{p['stock_code']} - {p['description'][:26]}" for p in items]
        rates = [p["return_rate_pct"] for p in items]

        fig, ax = plt.subplots(figsize=(11, 6))
        bars = ax.barh(labels, rates, color="#d62728", height=0.65)

        for bar, item in zip(bars, items):
            w = bar.get_width()
            ax.annotate(
                f" {w:.1f}% ({item['returned_qty']}/{item['sold_qty']})",
                xy=(w, bar.get_y() + bar.get_height() / 2),
                va="center", ha="left", fontsize=8.5
            )

        ax.set_title(
            f"Top {self.top_n} Products by Return Rate (Min Sales Transactions >= {self.min_tx_count})",
            fontsize=12.5, fontweight="bold", pad=12
        )
        ax.set_xlabel("Return Rate (% of Sold Quantity)", fontsize=10.5)
        ax.set_xlim(0, max(rates) * 1.22 if rates else 10)
        ax.xaxis.set_major_formatter(ticker.StrMethodFormatter("{x:.0f}%"))

        fig.savefig(self.plots_dir / "04_top_products_return_rate.png", dpi=300)
        plt.close(fig)
