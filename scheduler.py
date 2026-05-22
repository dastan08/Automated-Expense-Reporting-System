"""
APScheduler-based task scheduler.
Parses the SCHEDULE_CRON env var and runs fetch+report on a cron schedule.
"""

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from config.settings import settings
from config.logger import get_logger

logger = get_logger(__name__)


def run_full_pipeline():
    """Fetch emails → parse → generate reports."""
    from gmail_fetcher import GmailFetcher
    from database import db
    from reports import ExcelReportGenerator, CSVExporter

    logger.info("⏰ Scheduled run starting...")
    try:
        fetcher = GmailFetcher()
        fetcher.fetch_and_parse()

        orders = db.get_all_orders()
        ExcelReportGenerator().generate(orders)
        CSVExporter().export_all(orders)
        logger.info("⏰ Scheduled run complete.")
    except Exception as e:
        logger.error(f"Scheduled run failed: {e}", exc_info=True)


def start_scheduler():
    """Start the blocking scheduler."""
    # Parse cron expression: "minute hour day month day_of_week"
    cron_parts = settings.SCHEDULE_CRON.split()
    if len(cron_parts) != 5:
        logger.error(f"Invalid SCHEDULE_CRON: '{settings.SCHEDULE_CRON}'. Expected 5 fields.")
        return

    minute, hour, day, month, day_of_week = cron_parts
    trigger = CronTrigger(
        minute=minute, hour=hour, day=day, month=month, day_of_week=day_of_week
    )

    scheduler = BlockingScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(run_full_pipeline, trigger=trigger, id="gmail_parser")

    logger.info(f"Scheduler started. Next run: {scheduler.get_jobs()[0].next_run_time}")
    logger.info("Press Ctrl+C to stop.")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
