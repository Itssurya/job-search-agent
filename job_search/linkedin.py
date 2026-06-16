"""LinkedIn job search via Playwright + BeautifulSoup."""

import logging
import time
from urllib.parse import quote_plus, urljoin

from job_search.base import get_browser, get_page_html, job_dict, normalize_text, parse_html

logger = logging.getLogger(__name__)

LINKEDIN_BASE = "https://www.linkedin.com"
LINKEDIN_JOBS = "https://www.linkedin.com/jobs/search/"


# Past 24 hours filter: f_TPR=r86400 (seconds)
LINKEDIN_PAST_24H = "&f_TPR=r86400"


def search_linkedin(keywords: list, max_results: int = 25, past_24h_only: bool = True, location: str = "") -> list:
    jobs = []
    query = " ".join(keywords)
    url = f"{LINKEDIN_JOBS}?keywords={quote_plus(query)}"
    if location:
        url += f"&location={quote_plus(location)}"
    if past_24h_only:
        url += LINKEDIN_PAST_24H
    try:
        with get_browser() as browser:
            page = browser.new_page()
            page.set_extra_http_headers(
                {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/120.0"}
            )
            html = get_page_html(page, url, wait_selector="body", timeout=20000)
            page.close()
        soup = parse_html(html)
        cards = soup.select(".job-search-card, .jobs-search-results__list-item, [data-job-id]")
        if not cards:
            cards = soup.select(".scaffold-layout__list-container li")
        seen_links = set()
        for card in cards[:max_results]:
            a = card.select_one('a[href*="/jobs/view/"]') or card.select_one("a[href]")
            link = a.get("href", "") if a else ""
            if link and not link.startswith("http"):
                link = urljoin(LINKEDIN_BASE, link)
            # Strip query parameters to avoid duplicate entries
            if link and "?" in link:
                link = link.split("?")[0]
            if not link or link in seen_links:
                continue
            seen_links.add(link)
            title = normalize_text(card.select_one(".job-search-card__title, .job-card-list__title, h3"))
            company = normalize_text(card.select_one(".job-search-card__subtitle, .job-card-container__company-name, h4"))
            location = normalize_text(card.select_one(".job-search-card__location, .job-card-container__metadata-item"))
            description = normalize_text(card.select_one(".job-search-card__snippet, .job-card-list__snippet"))
            jobs.append(job_dict(title, company, location, link, description))
        time.sleep(1)
    except Exception as e:
        logger.warning("LinkedIn search error: %s", e)
    return jobs
