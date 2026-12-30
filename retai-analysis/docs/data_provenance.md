# Data Provenance & Conversion Documentation

- **Dataset Name:** Online Retail (UCI Machine Learning Repository)
- **Official Source URL:** https://archive.ics.uci.edu/dataset/352/online+retail
- **Original File:** `Online Retail.xlsx` (Single worksheet: `Online Retail`, 541,909 transaction rows)
- **Conversion Date:** 2026-12-13
- **Conversion Tool:** WPS Office Spreadsheets (Save As -> Other Formats -> CSV Comma delimited `*.csv`)
- **Output File:** `data/raw/online_retail.csv` - Encoding: Windows-1252 (cp1252)
- **Delimiter & Date Format:** Comma-separated (`,`), Date format `%m/%d/%Y %H:%M`
- **Data Integrity Guarantee:** No transaction rows, columns, or cell values were manually edited, filtered, or deleted during or after conversion. All cleaning and exclusion rules are programmatically enforced and logged by `src/parser.py`.

