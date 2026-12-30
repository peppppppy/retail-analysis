import csv
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from src.models import RecordStatus, Transaction


class TransactionParser:
    # StockCodes representing service fees or accounting adjustments rather than physical goods
    NON_PRODUCT_CODES: Set[str] = {
        "POST", "D", "M", "BANK CHARGES", "PADS", "DOT", "CRUK", "S", "AMAZONFEE", "B"
    }

    def __init__(self, config: Dict[str, Any]):
        self.input_file = Path(config["input_file"])
        self.date_format = config["date_format"]
        self.start_dt: datetime = config["filter"]["start_dt"]
        self.end_dt: datetime = config["filter"]["end_dt"]

        # Counters for the Data Quality Report
        self.quality_stats: Counter = Counter()
        self.inconsistent_invoices: Dict[str, List[str]] = defaultdict(list)

    def _open_csv(self):
        """Scan the entire file to select the proper encoding (UTF-8-SIG or CP1252 from WPS/Excel)."""
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                with self.input_file.open("r", encoding=enc, newline="") as test_f:
                    test_f.read()  # Read the entire file to ensure no mid-file byte decoding errors
                return self.input_file.open("r", encoding=enc, newline="")
            except UnicodeDecodeError:
                continue
        raise UnicodeDecodeError("utf-8", b"", 0, 1, "Unable to decode the CSV file with common encodings.")
    
    def parse_all(self) -> List[Transaction]:
        if not self.input_file.exists():
            raise FileNotFoundError(f"Input data file not found: {self.input_file}")

        transactions: List[Transaction] = []
        invoice_customers: Dict[str, Set[str]] = defaultdict(set)
        invoice_countries: Dict[str, Set[str]] = defaultdict(set)

        with self._open_csv() as f:
            reader = csv.DictReader(f)
            for idx, raw_row in enumerate(reader, start=2):  # Row 1 is the header
                self.quality_stats["total_raw_rows"] += 1
                tx = self._parse_row(idx, raw_row)

                # Check configured date range
                if tx.invoice_date is not None:
                    if not (self.start_dt <= tx.invoice_date <= self.end_dt):
                        self.quality_stats["excluded_out_of_date_range"] += 1
                        continue
                else:
                    # Keep rows with invalid dates in the INVALID list for reporting
                    pass

                # Track invoice consistency
                if tx.invoice_no:
                    invoice_countries[tx.invoice_no].add(tx.country)
                    if tx.customer_id:
                        invoice_customers[tx.invoice_no].add(tx.customer_id)

                transactions.append(tx)

        # Detect inconsistent invoices (same InvoiceNo with different CustomerIDs or Countries)
        for inv_no, cust_set in invoice_customers.items():
            if len(cust_set) > 1:
                self.quality_stats["inconsistent_invoice_multiple_customers"] += 1
                self.inconsistent_invoices[inv_no].append(f"Multiple CustomerIDs: {sorted(cust_set)}")

        for inv_no, country_set in invoice_countries.items():
            if len(country_set) > 1:
                self.quality_stats["inconsistent_invoice_multiple_countries"] += 1
                self.inconsistent_invoices[inv_no].append(f"Multiple Countries: {sorted(country_set)}")

        return transactions

    def _parse_row(self, row_num: int, row: Dict[str, str]) -> Transaction:
        invoice_no = (row.get("InvoiceNo") or "").strip()
        stock_code = (row.get("StockCode") or "").strip().upper()
        description = (row.get("Description") or "").strip()
        country = (row.get("Country") or "").strip() or "Unknown"

        # Normalize CustomerID (Excel/WPS sometimes saves it as '17850.0')
        raw_cust = (row.get("CustomerID") or "").strip()
        if raw_cust.endswith(".0"):
            raw_cust = raw_cust[:-2]
        customer_id = raw_cust if raw_cust else None

        if customer_id is None:
            self.quality_stats["warning_missing_customer_id"] += 1

        # 1. Validate date format
        raw_date = (row.get("InvoiceDate") or "").strip()
        invoice_date = None
        try:
            invoice_date = datetime.strptime(raw_date, self.date_format)
        except ValueError:
            self.quality_stats["invalid_date_format"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, 0, None, 0.0,
                customer_id, country, RecordStatus.INVALID, "INVALID_DATE_FORMAT"
            )

        # 2. Validate numeric types for Quantity and UnitPrice
        try:
            quantity = int(float((row.get("Quantity") or "0").strip()))
            unit_price = float((row.get("UnitPrice") or "0").strip())
        except ValueError:
            self.quality_stats["invalid_numeric_value"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, 0, invoice_date, 0.0,
                customer_id, country, RecordStatus.INVALID, "INVALID_NUMERIC_VALUE"
            )

        # 3. Check for missing or abnormal descriptions
        if not description or description in {"?", "??", "???"}:
            self.quality_stats["invalid_missing_description"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                customer_id, country, RecordStatus.INVALID, "MISSING_OR_UNKNOWN_DESCRIPTION"
            )

        # 4. Check for non-product StockCodes (shipping, discounts, adjustments, etc.)
        if stock_code in self.NON_PRODUCT_CODES or not stock_code:
            self.quality_stats["invalid_non_product_stock_code"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                customer_id, country, RecordStatus.INVALID, f"NON_PRODUCT_STOCK_CODE ({stock_code})"
            )

        # 5. Check for non-positive unit price (<= 0)
        if unit_price <= 0:
            self.quality_stats["invalid_non_positive_price"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                customer_id, country, RecordStatus.INVALID, "NON_POSITIVE_UNIT_PRICE"
            )

        # 6. Check for zero quantity
        if quantity == 0:
            self.quality_stats["invalid_zero_quantity"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                customer_id, country, RecordStatus.INVALID, "ZERO_QUANTITY"
            )

        # 7. Separate Cancellations / Returns (InvoiceNo starts with 'C' or Quantity < 0)
        is_cancelled_prefix = invoice_no.upper().startswith("C")
        if is_cancelled_prefix or quantity < 0:
            if is_cancelled_prefix and quantity > 0:
                # Business rule violation: cancelled invoice with positive quantity -> classify as INVALID
                self.quality_stats["invalid_cancel_with_positive_qty"] += 1
                return Transaction(
                    row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                    customer_id, country, RecordStatus.INVALID, "CANCEL_PREFIX_WITH_POSITIVE_QTY"
                )
            self.quality_stats["valid_returns_and_cancellations"] += 1
            return Transaction(
                row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
                customer_id, country, RecordStatus.RETURN_OR_CANCEL, None
            )

        # 8. Valid sales transaction
        self.quality_stats["valid_sales"] += 1
        return Transaction(
            row_num, invoice_no, stock_code, description, quantity, invoice_date, unit_price,
            customer_id, country, RecordStatus.VALID_SALE, None
        )
