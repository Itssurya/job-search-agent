"""Base scraper utilities: Playwright + BeautifulSoup."""

import logging
from contextlib import contextmanager
from typing import Generator

from bs4 import BeautifulSoup
from playwright.sync_api import Browser, Page, sync_playwright

from config import HEADLESS

logger = logging.getLogger(__name__)


@contextmanager
def get_browser() -> Generator[Browser, None, None]:
    """Launch Playwright browser (chromium). Yields browser; closes on exit."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        try:
            yield browser
        finally:
            browser.close()


def get_page_html(page: Page, url: str, wait_selector: str = "body", timeout: int = 30000) -> str:
    """Navigate to URL, wait for content, return HTML."""
    page.goto(url, wait_until="domcontentloaded", timeout=timeout)
    if wait_selector:
        try:
            page.wait_for_selector(wait_selector, timeout=timeout)
        except Exception:
            pass
    return page.content()


def parse_html(html: str) -> BeautifulSoup:
    """Parse HTML with BeautifulSoup."""
    return BeautifulSoup(html, "html.parser")


def normalize_text(tag) -> str:
    """Get stripped text from a tag or return empty string."""
    if tag is None:
        return ""
    return (tag.get_text(strip=True) if hasattr(tag, "get_text") else str(tag)).strip()


def job_dict(title: str, company: str, location: str, link: str, description: str) -> dict:
    """Standard job dict for all scrapers."""
    return {
        "title": title or "",
        "company": company or "",
        "location": location or "",
        "link": link or "",
        "description": description or "",
    }


def is_posted_within_24h(posted_text: str) -> bool:
    """
    Parse relative time strings (e.g. '2 hours ago', '1 day ago') and return True if within 24 hours.
    Returns False if text is empty or unparseable (strict).
    """
    import re
    if not posted_text or not isinstance(posted_text, str):
        return False
    text = posted_text.strip().lower()
    if not text:
        return False
    if "just now" in text or "today" in text or ("minute" in text and "ago" in text) or ("mins" in text and "ago" in text):
        return True
    # "X hour(s) ago"
    m = re.search(r"(\d+)\s*hour", text)
    if m:
        return int(m.group(1)) <= 24
    # "1 day ago" = 24h boundary; "2 days ago" = no
    m = re.search(r"(\d+)\s*day", text)
    if m:
        return int(m.group(1)) <= 1
    # "X week(s)" = no
    if "week" in text:
        return False
    return False
