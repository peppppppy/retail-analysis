import time
from src.analyzer import RetailAnalyzer
from src.config_loader import load_config
from src.parser import TransactionParser
from src.reporter import ReportGenerator
from src.visualizer import RetailVisualizer

def main() -> None:
    start_time = time.perf_counter()
    print("[1/5] Loading configuration...")
    config = load_config("config.json")

    print(f"[2/5] Parsing transactions from {config['input_file']}...")
    parser = TransactionParser(config)
    transactions = parser.parse_all()
    print(
        f"      -> Read {parser.quality_stats['total_raw_rows']:,} raw rows | "
        f"Valid sales: {parser.quality_stats['valid_sales']:,} | "
        f"Returns: {parser.quality_stats['valid_returns_and_cancellations']:,} | "
        f"Invalid: {len(transactions) - parser.quality_stats['valid_sales'] - parser.quality_stats['valid_returns_and_cancellations']:,}"
    )
    print("[3/5] Running NumPy & dictionary analytics...")
    analyzer = RetailAnalyzer(transactions, config)
    analysis_results = analyzer.run_all_analyses()
    print("[4/5] Generating CSV/TXT reports & 20-row validation sample...")
    reporter = ReportGenerator(config)
    reporter.generate_all(
        transactions=transactions,
        quality_stats=parser.quality_stats,
        inconsistent_invoices=parser.inconsistent_invoices,
        analysis=analysis_results,
    )
    print("[5/5] Generating Matplotlib visualizations...")
    visualizer = RetailVisualizer(config)
    visualizer.generate_all_plots(analysis_results)
    elapsed = time.perf_counter() - start_time
    print(f"\nDone in {elapsed:.2f}s! Check '{config['output_dir']}/reports' and '{config['output_dir']}/plots'.")

if __name__ == "__main__":
    main()

    