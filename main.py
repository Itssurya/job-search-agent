"""
AI Job Search Agent — main entry and scheduler.

Run job search daily at 9 AM (configurable via SCHEDULE_HOUR/SCHEDULE_MINUTE).
Options: --once (run once and exit), --cron-daily (crontab: search+email, no LLM), --search-only, --filter-only, --apply N.
Note: bare `python main.py` runs an infinite scheduler loop — use --cron-daily or --once in crontab.
"""

import argparse
import logging
import time

import schedule

from config import (
    EMAIL_TO,
    FROM_EMAIL,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
    SCHEDULE_HOUR,
    SCHEDULE_MINUTE,
)
import database
from agents.search_agent import run_search_agent
from agents.filter_agent import run_filter_agent
from agents.apply_agent import run_apply_agent_batch
from utils.email_sender import send_jobs_email

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_cron_daily(email_top_n: int = 20) -> dict:
    """
    Intended for system crontab / HTTP trigger: run once, exit.
    - Scrapes and inserts jobs (respects LOCATION_ALLOW / PAST_24H_ONLY in .env).
    - Emails newly inserted jobs if any.
    - If nothing new was inserted, emails a short digest of recent unapplied jobs (so you still get a daily mail when the inbox is quiet).
    Does not call Gemini/OpenAI.

    Returns a small dict for APIs / logging.
    """
    result = {
        "ok": True,
        "inserted": 0,
        "email_sent": False,
        "email_type": None,  # "new" | "digest" | None
        "message": "",
    }
    logger.info("Cron daily: search + email (no LLM)...")
    if not EMAIL_TO or not SMTP_HOST:
        logger.warning("Cron daily: EMAIL_TO / SMTP not set; running search only (no email).")
        run_search_agent(max_per_source=25)
        result["message"] = "search_only_no_email_config"
        return result

    inserted, new_jobs = run_search_agent(max_per_source=25, return_new_jobs=True)
    result["inserted"] = inserted
    if inserted > 0:
        send_jobs_email(
            to_email=EMAIL_TO,
            subject=f"Job Agent: {inserted} new job(s) found",
            jobs=new_jobs[:email_top_n],
            smtp_host=SMTP_HOST,
            smtp_port=SMTP_PORT,
            smtp_user=SMTP_USER,
            smtp_password=SMTP_PASSWORD,
            from_email=FROM_EMAIL or SMTP_USER,
        )
        logger.info("Cron daily: emailed %d new job(s).", min(inserted, email_top_n))
        result["email_sent"] = True
        result["email_type"] = "new"
        result["message"] = "emailed_new_jobs"
        return result

    database.connect_db()
    digest = database.get_unapplied_jobs(limit=email_top_n)
    if digest:
        send_jobs_email(
            to_email=EMAIL_TO,
            subject="Job Agent: daily digest (no new listings today)",
            jobs=digest,
            smtp_host=SMTP_HOST,
            smtp_port=SMTP_PORT,
            smtp_user=SMTP_USER,
            smtp_password=SMTP_PASSWORD,
            from_email=FROM_EMAIL or SMTP_USER,
        )
        logger.info("Cron daily: emailed digest of %d unapplied job(s).", len(digest))
        result["email_sent"] = True
        result["email_type"] = "digest"
        result["message"] = "emailed_digest"
    else:
        logger.info("Cron daily: no new jobs and no unapplied jobs to email.")
        result["message"] = "nothing_to_email"
    return result


def scheduled_pipeline(threshold: float = 60.0, email_top_n: int = 20, apply_top_n: int = 0):
    logger.info("Running scheduled job pipeline...")
    run_search_agent(max_per_source=25)
    scored = run_filter_agent(threshold=threshold, limit=200)

    # Email summary (optional)
    if EMAIL_TO and SMTP_HOST:
        if scored:
            jobs_for_email = [job for job, _score in scored[:email_top_n]]
            send_jobs_email(
                to_email=EMAIL_TO,
                subject=f"Job Agent: {len(jobs_for_email)} relevant jobs (threshold {threshold:.0f})",
                jobs=jobs_for_email,
                smtp_host=SMTP_HOST,
                smtp_port=SMTP_PORT,
                smtp_user=SMTP_USER,
                smtp_password=SMTP_PASSWORD,
                from_email=FROM_EMAIL or SMTP_USER,
            )
        else:
            # OpenAI quota exceeded or no jobs above threshold: send unranked recent jobs
            database.connect_db()
            fallback = database.get_unapplied_jobs(limit=email_top_n)
            if fallback:
                send_jobs_email(
                    to_email=EMAIL_TO,
                    subject="Job Agent: jobs found (OpenAI unavailable - unranked)",
                    jobs=fallback,
                    smtp_host=SMTP_HOST,
                    smtp_port=SMTP_PORT,
                    smtp_user=SMTP_USER,
                    smtp_password=SMTP_PASSWORD,
                    from_email=FROM_EMAIL or SMTP_USER,
                )

    # Auto-apply (optional)
    if apply_top_n > 0 and scored:
        jobs_to_apply = [job for job, _score in scored[:apply_top_n]]
        run_apply_agent_batch(jobs_to_apply, max_applications=apply_top_n)
    logger.info("Scheduled run finished.")


def main():
    parser = argparse.ArgumentParser(description="AI Job Search Agent")
    parser.add_argument("--once", action="store_true", help="Run pipeline once and exit")
    parser.add_argument("--search-only", action="store_true", help="Only run search agent and store in DB")
    parser.add_argument("--filter-only", action="store_true", help="Only run filter agent (score unapplied jobs)")
    parser.add_argument("--apply", type=int, metavar="N", help="Apply to top N filtered jobs (runs filter then apply)")
    parser.add_argument("--threshold", type=float, default=60.0, help="Relevance score threshold (default 60)")
    parser.add_argument("--email-top", type=int, default=20, help="Email top N filtered jobs (default 20)")
    parser.add_argument("--auto-apply-top", type=int, default=0, help="Auto-apply to top N jobs (default 0=off)")
    parser.add_argument(
        "--email-search",
        action="store_true",
        help="When used with --search-only, email only the newly found jobs (no OpenAI)",
    )
    parser.add_argument(
        "--cron-daily",
        action="store_true",
        help="For crontab: run once — search + email (no LLM). Prefer scripts/run_cron_daily.sh",
    )
    args = parser.parse_args()

    if args.cron_daily:
        run_cron_daily(email_top_n=args.email_top)
        return

    if args.search_only:
        if args.email_search and EMAIL_TO and SMTP_HOST:
            inserted, new_jobs = run_search_agent(max_per_source=25, return_new_jobs=True)
            if inserted > 0:
                send_jobs_email(
                    to_email=EMAIL_TO,
                    subject=f"Job Agent: {inserted} new jobs found",
                    jobs=new_jobs[: args.email_top],
                    smtp_host=SMTP_HOST,
                    smtp_port=SMTP_PORT,
                    smtp_user=SMTP_USER,
                    smtp_password=SMTP_PASSWORD,
                    from_email=FROM_EMAIL or SMTP_USER,
                )
        else:
            run_search_agent(max_per_source=25)
        return

    if args.filter_only:
        scored = run_filter_agent(threshold=args.threshold, limit=200)
        for j, s in scored[:20]:
            logger.info("  %.0f | %s @ %s", s, j.get("title"), j.get("company"))
        return

    if args.apply is not None:
        scored = run_filter_agent(threshold=args.threshold, limit=200)
        jobs = [j for j, _ in scored[: args.apply]]
        run_apply_agent_batch(jobs, max_applications=args.apply)
        return

    if args.once:
        scheduled_pipeline(threshold=args.threshold, email_top_n=args.email_top, apply_top_n=args.auto_apply_top)
        return

    schedule.every().day.at(f"{SCHEDULE_HOUR:02d}:{SCHEDULE_MINUTE:02d}").do(
        lambda: scheduled_pipeline(threshold=args.threshold, email_top_n=args.email_top, apply_top_n=args.auto_apply_top)
    )
    logger.info("Scheduler started. Next run: every day at %02d:%02d", SCHEDULE_HOUR, SCHEDULE_MINUTE)
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
