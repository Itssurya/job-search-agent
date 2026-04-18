"""Apply Agent: open job link, try to click apply / easy apply, upload resume if possible."""

import logging
import time
from typing import Optional

import database
from config import RESUME_PATH
from job_search.base import get_browser
from playwright.sync_api import Page

logger = logging.getLogger(__name__)


def _click_apply_or_easy_apply(page: Page) -> bool:
    selectors = [
        "button:has-text('Easy Apply')",
        "button:has-text('Apply')",
        "a:has-text('Easy Apply')",
        "a:has-text('Apply')",
        "[data-testid='apply-button']",
        ".apply-button",
    ]
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=2000):
                btn.click()
                return True
        except Exception:
            continue
    return False


def _upload_resume_if_any(page: Page, resume_path: Optional[str]) -> None:
    if not resume_path:
        return
    try:
        file_input = page.locator("input[type='file']").first
        if file_input.is_visible(timeout=1500):
            file_input.set_input_files(resume_path)
            logger.info("Resume file attached.")
    except Exception:
        pass


def run_apply_agent(job_id: int, job_link: str, resume_path: Optional[str] = None) -> bool:
    """
    Open job link, try to click Apply/Easy Apply, upload resume.
    Marks job as applied in DB after attempting.
    """
    resume_path = resume_path or RESUME_PATH or None
    try:
        with get_browser() as browser:
            page = browser.new_page()
            page.goto(job_link, wait_until="domcontentloaded", timeout=20000)
            time.sleep(2)
            clicked = _click_apply_or_easy_apply(page)
            if clicked:
                time.sleep(2)
                _upload_resume_if_any(page, resume_path)
            page.close()

        database.connect_db()
        database.mark_job_applied(job_id)
        logger.info("Apply agent: marked job_id=%s as applied", job_id)
        return True
    except Exception as e:
        logger.warning("Apply agent error for job_id=%s: %s", job_id, e)
        return False


def run_apply_agent_batch(job_list: list, resume_path: Optional[str] = None, max_applications: int = 10) -> int:
    applied_count = 0
    for job in job_list[:max_applications]:
        jid = job.get("id")
        link = job.get("link")
        if not jid or not link:
            continue
        if run_apply_agent(jid, link, resume_path):
            applied_count += 1
        time.sleep(2)
    return applied_count
