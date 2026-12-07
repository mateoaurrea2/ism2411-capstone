# ISM2411 Capstone — Accounts Payable Ledger Analysis

[![Capstone video](https://img.youtube.com/vi/d453MYLKc4A/0.jpg)](https://www.youtube.com/watch?v=d453MYLKc4A)

By Mateo Urrea. Who gets paid late, where the money goes, and what got entered twice: 5,000 vendor invoices from 2025.
Main finding: invoices on **Net 15** terms are paid late **51%** of the time vs **27%** for Net 30/60. The full write-up is in [`capstone_report.pdf`](capstone_report.pdf).

## How to run it
1. Install Python 3.10+ and the packages: `pip install pandas matplotlib seaborn`
2. From the project folder, run: `python capstone_mateourrea.py`
3. It reads `data/capstone_accounting.csv`, prints each step's results, saves 4 charts to `charts/`, and writes `data/clean_data.csv`.
4. (Optional) Rebuild the PDF report from the charts: `pip install reportlab`, then `python make_report.py`
