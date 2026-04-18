"""Load resume text for AI matching (plain text or PDF)."""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def load_resume_text(path: Optional[str]) -> str:
    """
    Load resume content as text. Supports .txt and .pdf (requires pdfplumber).
    Returns empty string if path is missing or unreadable.
    """
    if not path:
        return ""
    p = Path(path)
    if not p.exists():
        return ""
    try:
        if p.suffix.lower() == ".txt":
            return p.read_text(encoding="utf-8", errors="ignore").strip()
        if p.suffix.lower() == ".pdf":
            import pdfplumber

            with pdfplumber.open(p) as pdf:
                return "\n".join((page.extract_text() or "") for page in pdf.pages).strip()
        return p.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception as e:
        logger.warning("Could not load resume %s: %s", p, e)
        return ""
