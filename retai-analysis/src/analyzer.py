from collections import defaultdict
from typing import Any, Dict, List

import numpy as np

from src.models import RecordStatus, Transaction


class RetailAnalyzer:
    def __init__(self, transactions: List[Transaction], config: Dict[str, Any]):
        self.transactions = transactions
        self.min_tx_count: int = config["filter"]["min_transaction_count"]
        self.top_n: int = config["filter"]["top_n"]

        self.valid_sales: List[Transaction] = [
            tx for tx in transactions if tx.status == RecordStatus.VALID_SALE
        ]
        self.returns: List[Transaction] = [
            tx for tx in transactions if tx.status == RecordStatus.RETURN_OR_CANCEL
        ]
        self.invalid_records: List[Transaction] = [
            tx for tx in transactions if tx.status == RecordStatus.INVALID
        ]

    def run_all_analyses(self) -> Dict[str, Any]:
        """Run all summary analyses and return the results dictionary."""
        monthly_summary = self._summarize_by_month()
        product_summary = self._summarize_products()
        country_summary = self._summarize_by_country()
        customer_summary = self._summarize_by_customer()
        numpy_metrics = self._compute_numpy_metrics(monthly_summary)

        return {
            "overview": {
                "total_processed_in_range": len(self.transactions),
                "valid_sales_count": len(self.valid_sales),
                "returns_count": len(self.returns),
                "invalid_count": len(self.invalid_records),
                "total_gross_revenue": numpy_metrics["total_revenue"],
                "total_return_value": numpy_metrics["total_return_value"],
                "net_revenue": numpy_metrics["total_revenue"] - numpy_metrics["total_return_value"],
            },
            "numpy_metrics": numpy_metrics,
            "monthly": monthly_summary,
            "products": product_summary,
            "countries": country_summary,
            "customers": customer_summary,
        }

    def _summarize_by_month(self) -> List[Dict[str, Any]]:
        """Summarize revenue, quantity, and invoice count by month (YYYY-MM)."""
        data = defaultdict(lambda: {"revenue": 0.0, "quantity": 0, "invoices": set(), "tx_count": 0})

        for tx in self.valid_sales:
            if tx.invoice_date is None:
                continue
            month_key = tx.invoice_date.strftime("%Y-%m")
            data[month_key]["revenue"] += tx.revenue
            data[month_key]["quantity"] += tx.quantity
            data[month_key]["invoices"].add(tx.invoice_no)
            data[month_key]["tx_count"] += 1

        results = []
        for month in sorted(data.keys()):
            item = data[month]
            results.append({
                "month": month,
                "revenue": round(item["revenue"], 2),
                "quantity": item["quantity"],
                "invoice_count": len(item["invoices"]),
                "tx_count": item["tx_count"],
            })
        return results

    def _summarize_products(self) -> Dict[str, List[Dict[str, Any]]]:
        """Summarize by product: Top revenue, Top quantity, and Top return rate."""
        prod_stats = defaultdict(lambda: {
            "description": "",
            "sold_qty": 0,
            "returned_qty": 0,
            "revenue": 0.0,
            "sale_tx_count": 0,
            "return_tx_count": 0,
        })

        # Accumulate valid sales
        for tx in self.valid_sales:
            p = prod_stats[tx.stock_code]
            if not p["description"] and tx.description:
                p["description"] = tx.description
            p["sold_qty"] += tx.quantity
            p["revenue"] += tx.revenue
            p["sale_tx_count"] += 1

        # Accumulate returns / cancellations
        for tx in self.returns:
            p = prod_stats[tx.stock_code]
            if not p["description"] and tx.description:
                p["description"] = tx.description
            p["returned_qty"] += abs(tx.quantity)
            p["return_tx_count"] += 1

        all_products = []
        eligible_for_return_rate = []

        for code, info in prod_stats.items():
            sold_qty = info["sold_qty"]
            ret_qty = info["returned_qty"]
            total_tx = info["sale_tx_count"] + info["return_tx_count"]

            # Return rate by quantity: returned_qty / sold_qty (if sold_qty > 0)
            return_rate = (ret_qty / sold_qty * 100.0) if sold_qty > 0 else 0.0

            record = {
                "stock_code": code,
                "description": info["description"],
                "sold_qty": sold_qty,
                "returned_qty": ret_qty,
                "revenue": round(info["revenue"], 2),
                "sale_tx_count": info["sale_tx_count"],
                "return_tx_count": info["return_tx_count"],
                "return_rate_pct": round(return_rate, 2),
            }
            all_products.append(record)

            # Apply minimum transaction count threshold from config to avoid small-sample noise
            if info["sale_tx_count"] >= self.min_tx_count and sold_qty > 0:
                eligible_for_return_rate.append(record)

        top_by_revenue = sorted(all_products, key=lambda x: x["revenue"], reverse=True)[: self.top_n]
        top_by_quantity = sorted(all_products, key=lambda x: x["sold_qty"], reverse=True)[: self.top_n]
        top_by_return_rate = sorted(
            eligible_for_return_rate, key=lambda x: x["return_rate_pct"], reverse=True
        )[: self.top_n]

        return {
            "top_revenue": top_by_revenue,
            "top_quantity": top_by_quantity,
            "top_return_rate": top_by_return_rate,
            "total_unique_products": len(all_products),
            "eligible_return_products_count": len(eligible_for_return_rate),
        }

    def _summarize_by_country(self) -> List[Dict[str, Any]]:
        """Summarize revenue, quantity, and invoice count by country."""
        data = defaultdict(lambda: {"revenue": 0.0, "quantity": 0, "invoices": set(), "tx_count": 0})

        for tx in self.valid_sales:
            c = data[tx.country]
            c["revenue"] += tx.revenue
            c["quantity"] += tx.quantity
            c["invoices"].add(tx.invoice_no)
            c["tx_count"] += 1

        total_rev = sum(item["revenue"] for item in data.values()) or 1.0
        results = []
        for country, item in data.items():
            results.append({
                "country": country,
                "revenue": round(item["revenue"], 2),
                "revenue_share_pct": round(item["revenue"] / total_rev * 100.0, 2),
                "quantity": item["quantity"],
                "invoice_count": len(item["invoices"]),
                "tx_count": item["tx_count"],
            })

        return sorted(results, key=lambda x: x["revenue"], reverse=True)

    def _summarize_by_customer(self) -> List[Dict[str, Any]]:
        """Summarize by customer (only transactions with a valid CustomerID)."""
        data = defaultdict(lambda: {
            "country": "",
            "revenue": 0.0,
            "quantity": 0,
            "invoices": set(),
            "tx_count": 0,
        })

        for tx in self.valid_sales:
            if not tx.customer_id:
                continue
            cust = data[tx.customer_id]
            if not cust["country"]:
                cust["country"] = tx.country
            cust["revenue"] += tx.revenue
            cust["quantity"] += tx.quantity
            cust["invoices"].add(tx.invoice_no)
            cust["tx_count"] += 1

        results = []
        for cust_id, item in data.items():
            results.append({
                "customer_id": cust_id,
                "country": item["country"],
                "revenue": round(item["revenue"], 2),
                "quantity": item["quantity"],
                "invoice_count": len(item["invoices"]),
                "tx_count": item["tx_count"],
            })

        return sorted(results, key=lambda x: x["revenue"], reverse=True)

    def _compute_numpy_metrics(self, monthly_summary: List[Dict[str, Any]]) -> Dict[str, float]:
        """Compute descriptive statistics on revenue and quantity arrays using NumPy."""
        if not self.valid_sales:
            return {
                "total_revenue": 0.0,
                "total_return_value": 0.0,
                "tx_revenue_mean": 0.0,
                "tx_revenue_median": 0.0,
                "tx_revenue_std": 0.0,
                "tx_revenue_p90": 0.0,
                "monthly_revenue_mean": 0.0,
                "monthly_revenue_std": 0.0,
            }

        revenues_arr = np.array([tx.revenue for tx in self.valid_sales], dtype=np.float64)
        return_vals_arr = np.array(
            [abs(tx.quantity) * tx.unit_price for tx in self.returns], dtype=np.float64
        )
        monthly_arr = np.array([m["revenue"] for m in monthly_summary], dtype=np.float64)

        return {
            "total_revenue": round(float(np.sum(revenues_arr)), 2),
            "total_return_value": round(float(np.sum(return_vals_arr)), 2) if return_vals_arr.size > 0 else 0.0,
            "tx_revenue_mean": round(float(np.mean(revenues_arr)), 2),
            "tx_revenue_median": round(float(np.median(revenues_arr)), 2),
            "tx_revenue_std": round(float(np.std(revenues_arr)), 2),
            "tx_revenue_p90": round(float(np.percentile(revenues_arr, 90)), 2),
            "monthly_revenue_mean": round(float(np.mean(monthly_arr)), 2) if monthly_arr.size > 0 else 0.0,
            "monthly_revenue_std": round(float(np.std(monthly_arr)), 2) if monthly_arr.size > 0 else 0.0,
        }
