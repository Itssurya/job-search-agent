"""Naukri.com job search via Playwright + BeautifulSoup."""

import logging
import time
from urllib.parse import quote_plus, urljoin

from job_search.base import get_browser, get_page_html, is_posted_within_24h, job_dict, normalize_text, parse_html

logger = logging.getLogger(__name__)

NAUKRI_BASE = "https://www.naukri.com"
NAUKRI_JOBS = "https://www.naukri.com/python-machine-learning-jobs"


def search_naukri(keywords: list, max_results: int = 25, past_24h_only: bool = True, location: str = "") -> list:
    jobs = []
    query = "-".join(kw.lower().replace(" ", "-") for kw in keywords if kw.strip())
    loc_part = f"-in-{location.lower().replace(' ', '-')}" if location else ""
    url = f"https://www.naukri.com/{quote_plus(query).replace('+', '-')}-jobs{loc_part}" if query else NAUKRI_JOBS
    try:
        with get_browser() as browser:
            page = browser.new_page()
            page.set_extra_http_headers(
                {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/120.0"}
            )
            html = get_page_html(page, url, wait_selector="body", timeout=20000)
            page.close()
        soup = parse_html(html)
        cards = soup.select(".jobTuple, [data-job-id]")
        seen_links = set()
        for card in cards[: max_results * 3]:
            if len(jobs) >= max_results:
                break
            # Naukri often shows "Posted X days ago" in .job-details, .experience, or sibling
            posted_el = card.select_one(".job-details, .experience, [class*='posted'], [class*='date']")
            posted_text = normalize_text(posted_el) if posted_el else ""
            if past_24h_only and not is_posted_within_24h(posted_text):
                continue
            a = card.select_one('a[href*="job-listings"], a.title') or card.select_one("a[href]")
            link = a.get("href", "") if a else ""
            if link and not link.startswith("http"):
                link = urljoin(NAUKRI_BASE, link)
            # Strip query parameters
            if link and "?" in link:
                link = link.split("?")[0]
            if not link or link in seen_links or "naukri.com" not in link:
                continue
            seen_links.add(link)
            title = normalize_text(card.select_one(".title, .jobTupleTitle"))
            company = normalize_text(card.select_one(".companyName, .subTitle"))
            location = normalize_text(card.select_one(".location, .job-details"))
            description = normalize_text(card.select_one(".job-description, .snippet"))
            jobs.append(job_dict(title, company, location, link, description))
        time.sleep(1)
    except Exception as e:
        logger.warning("Naukri search error: %s", e)
    return jobs
