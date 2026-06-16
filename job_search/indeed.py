"""Indeed job search via Playwright + BeautifulSoup."""

import logging
import time
from urllib.parse import quote_plus, urljoin

from job_search.base import get_browser, get_page_html, job_dict, normalize_text, parse_html

logger = logging.getLogger(__name__)

INDEED_BASE = "https://www.indeed.com"
INDEED_JOBS = "https://www.indeed.com/jobs"


def search_indeed(keywords: list, max_results: int = 25, location: str = "") -> list:
    jobs = []
    query = " ".join(keywords)
    url = f"{INDEED_JOBS}?q={quote_plus(query)}"
    if location:
        url += f"&l={quote_plus(location)}"
    try:
        with get_browser() as browser:
            page = browser.new_page()
            page.set_extra_http_headers(
                {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/120.0"}
            )
            html = get_page_html(page, url, wait_selector="body", timeout=20000)
            page.close()
        soup = parse_html(html)
        cards = soup.select(".job_seen_beacon, [data-jk]")
        seen_links = set()
        for card in cards[:max_results]:
            a = (
                card.select_one('a[href*="/viewjob"]')
                or card.select_one('a[href*="/rc/clk"]')
                or card.select_one("a[href]")
            )
            link = a.get("href", "") if a else ""
            if link and not link.startswith("http"):
                link = urljoin(INDEED_BASE, link)
            # Strip query parameters
            if link and "?" in link:
                link = link.split("?")[0]
            if not link or link in seen_links:
                continue
            seen_links.add(link)
            title = normalize_text(card.select_one(".jobTitle, .jcs-JobTitle span"))
            company = normalize_text(card.select_one(".companyName, [data-testid='company-name']"))
            location = normalize_text(card.select_one(".companyLocation, [data-testid='text-location']"))
            description = normalize_text(card.select_one(".job-snippet, .jobCardShelfContainer"))
            jobs.append(job_dict(title, company, location, link, description))
        time.sleep(1)
    except Exception as e:
        logger.warning("Indeed search error: %s", e)
    return jobs
