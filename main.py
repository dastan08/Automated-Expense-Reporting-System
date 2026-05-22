"""
CLI entry point for the Gmail Order Parser.

Commands:
  fetch-emails      Fetch and parse emails from Gmail
  generate-report   Generate Excel report from cached orders
  export-csv        Export orders to CSV files
  monthly-summary   Print monthly spending summary to console
  run-all           fetch + report + export in one command
  schedule          Start the APScheduler daemon
  stats             Show database statistics
"""

import click
from datetime import datetime

from config.logger import get_logger

logger = get_logger("cli")


@click.group()
def cli():
    """
    📧 Gmail Order Parser — food & grocery spend tracker.
    Run 'python main.py --help' for available commands.
    """
    pass


@cli.command("fetch-emails")
@click.option("--max", "max_emails", default=None, type=int, help="Max emails to fetch (overrides .env)")
@click.option("--from-date", default=None, help="Fetch emails after this date (YYYY-MM-DD)")
def fetch_emails(max_emails, from_date):
    """Fetch and parse new emails from Gmail."""
    from gmail_fetcher import GmailFetcher
    from config.settings import settings

    if max_emails:
        settings.MAX_EMAILS = max_emails
    if from_date:
        settings.FETCH_FROM_DATE = from_date

    click.echo("🔍 Connecting to Gmail...")
    fetcher = GmailFetcher()
    count = fetcher.fetch_and_parse()
    click.echo(f"✅ Done. {count} new orders parsed.")


@cli.command("generate-report")
@click.option("--output", default=None, help="Output filename (default: timestamped)")
@click.option("--platform", default=None, help="Filter by platform name")
def generate_report(output, platform):
    """Generate Excel report from cached orders."""
    from database import db
    from reports import ExcelReportGenerator

    click.echo("📊 Generating Excel report...")
    if platform:
        orders = db.get_orders_by_platform(platform)
        click.echo(f"   Filtered to platform: {platform} ({len(orders)} orders)")
    else:
        orders = db.get_all_orders()

    if not orders:
        click.echo("⚠️  No orders found in database. Run 'fetch-emails' first.")
        return

    path = ExcelReportGenerator().generate(orders, filename=output)
    click.echo(f"✅ Report saved: {path}")


@cli.command("export-csv")
def export_csv():
    """Export all orders to CSV files."""
    from database import db
    from reports import CSVExporter

    click.echo("📤 Exporting orders to CSV...")
    orders = db.get_all_orders()
    if not orders:
        click.echo("⚠️  No orders in database.")
        return

    files = CSVExporter().export_all(orders)
    click.echo(f"✅ {len(files)} CSV files created in exports/")


@cli.command("monthly-summary")
@click.option("--year", default=None, type=int, help="Filter by year")
def monthly_summary(year):
    """Print monthly spending summary to the console."""
    import pandas as pd
    from database import db

    orders = db.get_all_orders()
    if not orders:
        click.echo("⚠️  No orders in database.")
        return

    df = pd.DataFrame(orders)
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["amount"]     = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
    df["month"]      = df["order_date"].dt.to_period("M")
    df["year"]       = df["order_date"].dt.year

    if year:
        df = df[df["year"] == year]

    confirmed = df[df["status"] != "Cancelled"]
    monthly = (
        confirmed.groupby("month")
        .agg(orders=("order_id", "count"), total=("amount", "sum"))
        .reset_index()
        .sort_values("month")
    )

    click.echo("\n📅 Monthly Spending Summary")
    click.echo("─" * 42)
    click.echo(f"{'Month':<14} {'Orders':>8} {'Total Spend':>14}")
    click.echo("─" * 42)

    grand_total = 0
    grand_orders = 0
    for _, row in monthly.iterrows():
        click.echo(f"{str(row['month']):<14} {row['orders']:>8} ₹{row['total']:>12,.2f}")
        grand_total += row["total"]
        grand_orders += row["orders"]

    click.echo("─" * 42)
    click.echo(f"{'TOTAL':<14} {grand_orders:>8} ₹{grand_total:>12,.2f}")
    click.echo()


@cli.command("run-all")
def run_all():
    """Run full pipeline: fetch emails → generate report → export CSV."""
    from gmail_fetcher import GmailFetcher
    from database import db
    from reports import ExcelReportGenerator, CSVExporter

    click.echo("🚀 Running full pipeline...")

    click.echo("  1/3 Fetching emails...")
    count = GmailFetcher().fetch_and_parse()
    click.echo(f"      → {count} new orders parsed")

    orders = db.get_all_orders()

    click.echo("  2/3 Generating Excel report...")
    path = ExcelReportGenerator().generate(orders)
    click.echo(f"      → {path}")

    click.echo("  3/3 Exporting CSV...")
    files = CSVExporter().export_all(orders)
    click.echo(f"      → {len(files)} files created")

    click.echo("\n✅ All done!")


@cli.command("schedule")
def schedule():
    """Start the APScheduler daemon for automatic runs."""
    from scheduler import start_scheduler
    from config.settings import settings
    click.echo(f"⏰ Starting scheduler with cron: '{settings.SCHEDULE_CRON}'")
    start_scheduler()


@cli.command("stats")
def stats():
    """Show database statistics."""
    from database import db
    s = db.get_stats()
    click.echo(f"\n📦 Total Orders in DB: {s['total_orders']}")
    click.echo("\nBy Platform:")
    for p in s["by_platform"]:
        click.echo(f"  {p['platform']:<22} {p['count']:>5} orders   ₹{(p['total'] or 0):>10,.2f}")
    click.echo()


if __name__ == "__main__":
    cli()
