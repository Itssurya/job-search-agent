"""Search Agent: run all job scrapers and store results in Neon DB."""

import logging
from typing import List

import database
from config import JOB_KEYWORDS, LOCATION_ALLOW, MODE_ALLOW, PAST_24H_ONLY
from job_search import search_indeed, search_linkedin, search_naukri, search_wellfound

logger = logging.getLogger(__name__)

def _passes_location_filter(location: str) -> bool:
    """
    If LOCATION_ALLOW/MODE_ALLOW are empty -> allow all.
    Otherwise, require:
      - location contains any LOCATION_ALLOW term (if provided)
      - and location contains any MODE_ALLOW term (if provided)
    """
    loc = (location or "").strip().lower()
    if not LOCATION_ALLOW and not MODE_ALLOW:
        return True
    if LOCATION_ALLOW and not any(term in loc for term in LOCATION_ALLOW):
        return False
    if MODE_ALLOW and not any(term in loc for term in MODE_ALLOW):
        return False
    return True


def run_search_agent(max_per_source: int = 25, return_new_jobs: bool = False):
    """
    Run job search on LinkedIn, Wellfound, Naukri, Indeed.
    Store each job in the database (duplicates by link are skipped).
    Returns total number of new jobs inserted.
    """
    database.connect_db()
    database.create_table()
    keywords = JOB_KEYWORDS or ["Python", "Machine Learning"]

    primary_location = LOCATION_ALLOW[0] if LOCATION_ALLOW else ""
    all_jobs: List[dict] = []
    for name, search_fn, supports_24h in [
        ("LinkedIn", search_linkedin, True),
        ("Wellfound", search_wellfound, True),
        ("Naukri", search_naukri, True),
        ("Indeed", search_indeed, False),
    ]:
        try:
            if supports_24h:
                jobs = search_fn(keywords, max_results=max_per_source, past_24h_only=PAST_24H_ONLY, location=primary_location)
            else:
                jobs = search_fn(keywords, max_results=max_per_source, location=primary_location)
            all_jobs.extend(jobs)
            logger.info("%s: found %d jobs", name, len(jobs))
        except Exception as e:
            logger.warning("%s failed: %s", name, e)

    inserted = 0
    new_jobs: List[dict] = []
    for job in all_jobs:
        if not _passes_location_filter(job.get("location", "")):
            continue
        link = job.get("link") or ""
        if not link:
            continue
        try:
            job_id = database.insert_job(
                title=job.get("title", ""),
                company=job.get("company", ""),
                location=job.get("location", ""),
                link=link,
                description=job.get("description", ""),
            )
            if job_id is not None:
                inserted += 1
                # Keep only the minimal fields needed for emailing
                new_jobs.append(
                    {
                        "id": job_id,
                        "title": job.get("title", ""),
                        "company": job.get("company", ""),
                        "location": job.get("location", ""),
                        "link": link,
                    }
                )
        except Exception:
            continue

    logger.info("Search agent finished: %d new jobs stored (total found: %d)", inserted, len(all_jobs))
    if return_new_jobs:
        return inserted, new_jobs
    return inserted
