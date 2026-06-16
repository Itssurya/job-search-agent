"""Wellfound (AngelList) job search via Playwright + BeautifulSoup."""

import logging
import time
from urllib.parse import quote_plus, urljoin

from job_search.base import get_browser, get_page_html, is_posted_within_24h, job_dict, normalize_text, parse_html

logger = logging.getLogger(__name__)

WELLFOUND_BASE = "https://wellfound.com"
WELLFOUND_JOBS = "https://wellfound.com/jobs"


def search_wellfound(keywords: list, max_results: int = 25, past_24h_only: bool = True, location: str = "") -> list:
    jobs = []
    query = " ".join(keywords)
    if location:
        query += f" in {location}"
    url = f"{WELLFOUND_JOBS}?query={quote_plus(query)}"
    try:
        with get_browser() as browser:
            page = browser.new_page()
            page.set_extra_http_headers(
                {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/120.0"}
            )
            html = get_page_html(page, url, wait_selector="body", timeout=20000)
            page.close()
        soup = parse_html(html)
        anchors = soup.select("a[href*='/jobs/']")
        seen_links = set()
        for a in anchors[: max_results * 3]:
            if len(jobs) >= max_results:
                break
            link = a.get("href", "")
            if link and not link.startswith("http"):
                link = urljoin(WELLFOUND_BASE, link)
            # Strip query parameters
            if link and "?" in link:
                link = link.split("?")[0]
            if not link or link in seen_links or "/jobs/" not in link:
                continue
            # Use parent card text for "posted X ago" (Wellfound may show it in the card)
            parent = a.parent
            card_text = ""
            for _ in range(5):
                if parent:
                    card_text = normalize_text(parent)
                    if card_text and ("ago" in card_text or "day" in card_text or "hour" in card_text):
                        break
                parent = parent.parent if parent else None
            # Strict: if we can't find a "posted X ago" text, skip when past_24h_only=True
            if past_24h_only and not is_posted_within_24h(card_text):
                continue
            seen_links.add(link)
            title = normalize_text(a.select_one("h3")) or normalize_text(a)
            jobs.append(job_dict(title, "", "", link, ""))
        time.sleep(1)
    except Exception as e:
        logger.warning("Wellfound search error: %s", e)
    return jobs
