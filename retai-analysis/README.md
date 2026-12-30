# Online Retail Orders, Returns, and Product Analytics

An offline, reproducible Python analytics pipeline built from scratch (without Pandas) to ingest, clean, validate, and analyze real-world UK retail transactions from the **UCI Online Retail** dataset.

---

## 1. Project Overview & Objectives
Real-world retail transaction logs contain cancelled invoices, negative quantities, missing customer identifiers, zero-priced items, and non-merchandise service codes. This tool enforces transparent, documented business rules using an Object-Oriented Programming (OOP) architecture, standard Python libraries, `NumPy`, and `Matplotlib` to generate auditable summary reports and visual insights.

### Key Capabilities
- **Transparent Data Governance:** Separates **541,909 raw records** into `VALID_SALE` (527,930), `RETURN_OR_CANCEL` (8,706), and `INVALID` (5,273) with full exclusion logs.
- **Strict Revenue Calculation:** Computes revenue ($\text{Quantity} \times \text{UnitPrice}$) exclusively after transaction validation.
- **Multi-Dimensional Aggregation:** Summarizes performance by **Month**, **Product (`StockCode`)**, **Country**, and **Customer (`CustomerID`)**.
- **Noise-Filtered Return Rate Analysis:** Applies a configurable minimum transaction count threshold (`min_transaction_count`) to prevent small-sample distortion.
- **Configurable Execution:** All date filters, thresholds, and Top-$N$ parameters are controlled externally via `config.json`.

---

## 2. Project Structure

```text
retail-analytics/
├── data/
│   └── raw/
│       └── online_retail.csv          # Converted CSV from UCI Online Retail.xlsx (not tracked if >50MB)
├── docs/
│   ├── data_provenance.md             # Source URL, XLSX-to-CSV conversion steps, and encoding log
│   └── manual_validation.md           # Human-verified mapping of 20 sample raw transactions
├── output/
│   ├── reports/
│   │   ├── summary_report.txt         # Executive text summary & NumPy descriptive statistics
│   │   ├── data_quality_report.csv    # Record counts for every cleaning/exclusion rule
│   │   ├── monthly_summary.csv        # Monthly revenue, quantity, and invoice counts
│   │   ├── country_summary.csv        # Country-level revenue and market share
│   │   ├── top_customers_summary.csv  # Top 100 customers (valid CustomerID only)
│   │   ├── top_products_by_revenue.csv
│   │   ├── top_products_by_return_rate.csv
│   │   └── manual_validation_20_rows.csv
│   └── plots/
│       ├── 01_monthly_revenue_trend.png
│       ├── 02_top_products_revenue.png
│       ├── 03_top_countries_revenue.png
│       └── 04_top_products_return_rate.png
├── src/
│   ├── __init__.py
│   ├── config_loader.py               # JSON configuration parser & date-range validator
│   ├── models.py                      # Transaction dataclass & RecordStatus enum
│   ├── parser.py                      # CSV reader, encoding detector, and business rule engine
│   ├── analyzer.py                    # Dictionary & NumPy aggregation engine
│   ├── reporter.py                    # CSV/TXT report & 20-row validation sample generator
│   └── visualizer.py                  # Matplotlib 300-DPI chart generator
├── config.json                        # User-editable runtime parameters
├── main.py                            # Main pipeline entry point
└── README.md
```

---

## 3. Installation & Setup

### Prerequisites
- **Python 3.11+**
- Required third-party libraries: `numpy`, `matplotlib` *(Note: `pandas` is intentionally excluded per project constraints).*

### Step 1: Install Dependencies
```bash
pip install numpy matplotlib
```

### Step 2: Prepare the Dataset
1. Download the official dataset from the [UCI Machine Learning Repository - Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail).
2. Open `Online Retail.xlsx` in Excel, LibreOffice Calc, or WPS Spreadsheets and export it directly as **CSV (Comma delimited) (`*.csv`)** without editing any cells.
3. Place the exported file at `data/raw/online_retail.csv`. *(Refer to `docs/data_provenance.md` for full conversion documentation).*

---

## 4. Configuration (`config.json`)

Modify `config.json` to customize analysis parameters without changing source code:

```json
{
  "input_file": "data/raw/online_retail.csv",
  "output_dir": "output",
  "date_format": "%m/%d/%Y %H:%M",
  "filter": {
    "start_date": "2010-12-01",
    "end_date": "2011-12-31",
    "min_transaction_count": 50,
    "top_n": 10
  }
}
```

| Parameter | Description |
| :--- | :--- |
| `input_file` | Path to the raw CSV transaction file. |
| `output_dir` | Directory where `reports/` and `plots/` will be generated. |
| `date_format` | `strptime` format matching `InvoiceDate` in the CSV (`%m/%d/%Y %H:%M`). |
| `start_date` / `end_date` | Inclusive date filter (`YYYY-MM-DD`). |
| `min_transaction_count` | Minimum valid sales transactions required for a product to be ranked in return-rate analysis. |
| `top_n` | Number of top items displayed in summary tables and charts. |

---

## 5. How to Run

Execute the main pipeline from the project root directory:

```bash
python main.py
```

All reports and plots will be generated automatically in `output/reports/` and `output/plots/`.

---

## 6. Business Rules & Data Cleaning Logic

Every raw record is evaluated sequentially in `src/parser.py`:

1. **Date & Numeric Parsing:** Rows with unparseable dates or non-numeric `Quantity`/`UnitPrice` are classified as `INVALID`.
2. **Description Check:** Rows with empty descriptions or placeholders (`?`, `??`, `???`) are classified as `INVALID`.
3. **Non-Product Stock Codes:** Accounting adjustments and service fees (`POST`, `D`, `M`, `BANK CHARGES`, `PADS`, `DOT`, `CRUK`, `S`, `AMAZONFEE`, `B`) are classified as `INVALID`.
4. **Non-Positive Prices & Zero Quantities:** Rows with `UnitPrice <= 0` or `Quantity == 0` are classified as `INVALID`.
5. **Cancellations & Returns:** Invoices starting with `'C'` (with negative quantity) or rows with `Quantity < 0` (`UnitPrice > 0`) are classified as `RETURN_OR_CANCEL`. Invoices starting with `'C'` that have `Quantity > 0` are flagged as `INVALID`.
6. **Valid Sales:** Remaining records (`Quantity > 0`, `UnitPrice > 0`) are classified as `VALID_SALE` and included in gross revenue.
7. **Missing `CustomerID` Handling:** Retained in store-wide, monthly, product, and country totals to prevent revenue understatement, but excluded from customer-level rankings.

---

## 7. Team Contributions

| Role | Responsibilities | Key Deliverables |
| :--- | :--- | :--- |
| **Member 1** | Data Conversion, Provenance & OOP Core | `docs/data_provenance.md`, `config.json`, `src/config_loader.py`, `src/models.py` |
| **Member 2** | Transaction Parser & Data Quality Engine | `src/parser.py`, `data_quality_report.csv`, `inconsistent_invoices.csv` |
| **Member 3** | NumPy & Dictionary Analytics Engine | `src/analyzer.py`, `src/reporter.py`, `summary_report.txt` |
| **Member 4** | Visualization, Manual Validation & Docs | `src/visualizer.py`, 4 Matplotlib plots, `docs/manual_validation.md`, `README.md` |