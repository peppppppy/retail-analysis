import csv
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from src.models import RecordStatus, Transaction


class ReportGenerator:
    def __init__(self, config: Dict[str, Any]):
        self.output_dir = Path(config["output_dir"]) / "reports"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.top_n: int = config["filter"]["top_n"]
        self.min_tx_count: int = config["filter"]["min_transaction_count"]

    def generate_all(
        self,
        transactions: List[Transaction],
        quality_stats: Counter,
        inconsistent_invoices: Dict[str, List[str]],
        analysis: Dict[str, Any],
    ) -> None:
        self._write_data_quality_report(quality_stats, inconsistent_invoices)
        self._write_csv_summaries(analysis)
        self._write_text_summary(quality_stats, analysis)
        self._write_manual_validation_sample(transactions)

    def _write_data_quality_report(
        self, quality_stats: Counter, inconsistent_invoices: Dict[str, List[str]]
    ) -> None:
        """Export the data quality report listing record counts for each rule."""
        path = self.output_dir / "data_quality_report.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Rule_Or_Metric", "Record_Count", "Description"])

            descriptions = {
                "total_raw_rows": "Total number of raw rows read from the CSV file",
                "excluded_out_of_date_range": "Excluded due to falling outside the configured date range",
                "valid_sales": "Valid sales transactions (Quantity > 0, UnitPrice > 0, no 'C' prefix)",
                "valid_returns_and_cancellations": "Valid cancellations or returns (InvoiceNo starts with 'C' or Quantity < 0)",
                "invalid_date_format": "Invalid: Unparseable InvoiceDate format",
                "invalid_numeric_value": "Invalid: Non-numeric value in Quantity or UnitPrice",
                "invalid_missing_description": "Invalid: Missing product description or placeholder '?'",
                "invalid_non_product_stock_code": "Invalid: Non-product stock code (POST, D, M, BANK CHARGES...)",
                "invalid_non_positive_price": "Invalid: Unit price <= 0",
                "invalid_zero_quantity": "Invalid: Quantity equals 0",
                "invalid_cancel_with_positive_qty": "Invalid: InvoiceNo starts with 'C' but Quantity > 0",
                "warning_missing_customer_id": "Warning: Missing CustomerID (retained in overall revenue, excluded from customer stats)",
                "inconsistent_invoice_multiple_customers": "Warning: Invoice associated with multiple distinct CustomerIDs",
                "inconsistent_invoice_multiple_countries": "Warning: Invoice associated with multiple distinct Countries",
            }

            for key, desc in descriptions.items():
                writer.writerow([key, quality_stats.get(key, 0), desc])

        # If any inconsistent invoices exist, export a detailed log for inspection
        if inconsistent_invoices:
            inc_path = self.output_dir / "inconsistent_invoices.csv"
            with inc_path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["InvoiceNo", "Issues"])
                for inv, issues in sorted(inconsistent_invoices.items()):
                    writer.writerow([inv, " | ".join(issues)])

    def _write_csv_summaries(self, analysis: Dict[str, Any]) -> None:
        """Export detailed summary tables to CSV format."""
        # 1. By month
        self._save_dicts_to_csv(
            self.output_dir / "monthly_summary.csv",
            analysis["monthly"],
            ["month", "revenue", "quantity", "invoice_count", "tx_count"],
        )

        # 2. By country
        self._save_dicts_to_csv(
            self.output_dir / "country_summary.csv",
            analysis["countries"],
            ["country", "revenue", "revenue_share_pct", "quantity", "invoice_count", "tx_count"],
        )

        # 3. By customer (Top 100 highest-spending customers)
        self._save_dicts_to_csv(
            self.output_dir / "top_customers_summary.csv",
            analysis["customers"][:100],
            ["customer_id", "country", "revenue", "quantity", "invoice_count", "tx_count"],
        )

        # 4. Top products by revenue & return rate
        prod_fields = [
            "stock_code", "description", "sold_qty", "returned_qty",
            "revenue", "sale_tx_count", "return_tx_count", "return_rate_pct"
        ]
        self._save_dicts_to_csv(
            self.output_dir / "top_products_by_revenue.csv",
            analysis["products"]["top_revenue"],
            prod_fields,
        )
        self._save_dicts_to_csv(
            self.output_dir / "top_products_by_return_rate.csv",
            analysis["products"]["top_return_rate"],
            prod_fields,
        )

    def _save_dicts_to_csv(self, path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row.get(k, "") for k in fieldnames})

    def _write_text_summary(self, quality_stats: Counter, analysis: Dict[str, Any]) -> None:
        """Export a formatted TXT summary report presenting the analysis results."""
        ov = analysis["overview"]
        np_m = analysis["numpy_metrics"]
        path = self.output_dir / "summary_report.txt"

        lines = [
            "=" * 72,
            "ONLINE RETAIL ORDERS, RETURNS AND PRODUCT ANALYTICS - SUMMARY REPORT",
            "=" * 72,
            "",
            "1. OVERVIEW & DATA QUALITY SUMMARY",
            f"   - Total Raw Rows Read          : {quality_stats['total_raw_rows']:,}",
            f"   - Records Within Date Range    : {ov['total_processed_in_range']:,}",
            f"   - Valid Sales Records          : {ov['valid_sales_count']:,}",
            f"   - Returns / Cancellations      : {ov['returns_count']:,}",
            f"   - Invalid / Excluded Records   : {ov['invalid_count']:,}",
            f"   - Missing CustomerID (Warning) : {quality_stats['warning_missing_customer_id']:,}",
            "",
            "2. REVENUE & NUMPY STATISTICAL METRICS (GBP £)",
            f"   - Gross Sales Revenue          : £{ov['total_gross_revenue']:,.2f}",
            f"   - Total Return / Cancel Value  : £{ov['total_return_value']:,.2f}",
            f"   - Net Revenue                  : £{ov['net_revenue']:,.2f}",
            f"   - Transaction Revenue Mean     : £{np_m['tx_revenue_mean']:,.2f}",
            f"   - Transaction Revenue Median   : £{np_m['tx_revenue_median']:,.2f}",
            f"   - Transaction Revenue Std Dev  : £{np_m['tx_revenue_std']:,.2f}",
            f"   - Transaction Revenue P90      : £{np_m['tx_revenue_p90']:,.2f}",
            f"   - Monthly Revenue Mean         : £{np_m['monthly_revenue_mean']:,.2f}",
            "",
            f"3. TOP {self.top_n} PRODUCTS BY REVENUE",
        ]

        for idx, p in enumerate(analysis["products"]["top_revenue"], start=1):
            lines.append(
                f"   {idx:2d}. [{p['stock_code']}] {p['description'][:35]:<35} | "
                f"Rev: £{p['revenue']:>10,.2f} | Sold: {p['sold_qty']:>6,}"
            )

        lines.extend([
            "",
            f"4. TOP {self.top_n} PRODUCTS BY RETURN RATE (Min Sales Tx >= {self.min_tx_count})",
        ])
        for idx, p in enumerate(analysis["products"]["top_return_rate"], start=1):
            lines.append(
                f"   {idx:2d}. [{p['stock_code']}] {p['description'][:35]:<35} | "
                f"Return Rate: {p['return_rate_pct']:>6.2f}% ({p['returned_qty']}/{p['sold_qty']})"
            )

        lines.extend([
            "",
            f"5. TOP {self.top_n} COUNTRIES BY REVENUE",
        ])
        for idx, c in enumerate(analysis["countries"][: self.top_n], start=1):
            lines.append(
                f"   {idx:2d}. {c['country']:<22} | Rev: £{c['revenue']:>11,.2f} ({c['revenue_share_pct']:>5.2f}%)"
            )

        lines.extend([
            "",
            f"6. TOP {self.top_n} CUSTOMERS BY REVENUE (Valid CustomerID Only)",
        ])
        for idx, cust in enumerate(analysis["customers"][: self.top_n], start=1):
            lines.append(
                f"   {idx:2d}. ID: {cust['customer_id']:<8} ({cust['country']:<15}) | "
                f"Rev: £{cust['revenue']:>10,.2f} | Invoices: {cust['invoice_count']}"
            )

        lines.append("=" * 72)
        path.write_text("\n".join(lines), encoding="utf-8")

    def _write_manual_validation_sample(self, transactions: List[Transaction]) -> None:
        """Extract a diverse 20-row sample for manual cross-verification by the team."""
        sample: List[Transaction] = []
        seen_rows = set()

        def pick(predicate, limit: int):
            count = 0
            for tx in transactions:
                if tx.row_number not in seen_rows and predicate(tx):
                    sample.append(tx)
                    seen_rows.add(tx.row_number)
                    count += 1
                    if count >= limit:
                        break

        # Sample diverse scenarios: valid with ID, valid without ID, returns, and error types
        pick(lambda t: t.status == RecordStatus.VALID_SALE and t.customer_id is not None, 6)
        pick(lambda t: t.status == RecordStatus.VALID_SALE and t.customer_id is None, 3)
        pick(lambda t: t.status == RecordStatus.RETURN_OR_CANCEL, 5)
        pick(lambda t: t.status == RecordStatus.INVALID and t.invalid_reason == "MISSING_OR_UNKNOWN_DESCRIPTION", 2)
        pick(lambda t: t.status == RecordStatus.INVALID and t.invalid_reason == "NON_POSITIVE_UNIT_PRICE", 2)
        pick(lambda t: t.status == RecordStatus.INVALID and "NON_PRODUCT_STOCK_CODE" in (t.invalid_reason or ""), 2)

        # If fewer than 20 rows (due to narrow date filters), fill from the start of the list
        if len(sample) < 20:
            pick(lambda t: True, 20 - len(sample))

        sample.sort(key=lambda x: x.row_number)
        path = self.output_dir / "manual_validation_20_rows.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "CSV_Row_Number", "InvoiceNo", "StockCode", "Description",
                "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country",
                "Code_Assigned_Status", "Reason_If_Invalid", "Computed_Revenue",
                "Manual_Check_Status (Verified)"
            ])
            for tx in sample:
                date_str = tx.invoice_date.strftime("%Y-%m-%d %H:%M") if tx.invoice_date else "INVALID_DATE"
                writer.writerow([
                    tx.row_number, tx.invoice_no, tx.stock_code, tx.description,
                    tx.quantity, date_str, tx.unit_price, tx.customer_id or "",
                    tx.country, tx.status.value, tx.invalid_reason or "",
                    round(tx.revenue, 2), "PENDING_HUMAN_REVIEW"
                ])
