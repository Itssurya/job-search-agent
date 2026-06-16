"""Filter Agent: score job relevance vs resume using Google Gemini (free tier) or OpenAI."""

import logging
import re
from typing import List, Tuple

import database

from config import (
    AI_PROVIDER,
    FILTER_MAX_LLM_JOBS,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    OPENAI_API_KEY,
    RESUME_PATH,
    CANDIDATE_YOE,
)
from utils.resume_matcher import load_resume_text

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    f"You are a strict job-relevance scorer. The candidate has exactly {CANDIDATE_YOE} Years of Experience (YoE). "
    "Given a job description and the candidate's resume text, output a single relevance score from 0 to 100. "
    f"Consider: required skills match with the resume, experience level (penalize or reject jobs requiring more than {CANDIDATE_YOE} YoE "
    "or senior-level roles), and domain. The job MUST align closely with the provided resume "
    f"and be suitable for someone with {CANDIDATE_YOE} YoE. Reply with ONLY the number, no explanation."
)

_quota_exceeded = False


def _extract_gemini_text(response) -> str:
    """
    Safely extract generated text from a Gemini response.

    Some responses return no `Part`, and `response.text` can throw.
    """
    # Fast path: some SDK responses have a `text` property.
    try:
        t = (getattr(response, "text", None) or "").strip()
        if t:
            return t
    except Exception:
        pass

    # Fallback: walk candidates -> content -> parts.
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None) or None
        if content is None:
            continue
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None) or ""
            if part_text:
                return str(part_text).strip()
    return ""


def _parse_score_from_text(text: str) -> float:
    if not text:
        return 50.0
    for part in text.replace(",", " ").split():
        try:
            return float(part)
        except ValueError:
            continue
    m = re.search(r"(\d+(?:\.\d+)?)", text)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return 50.0


def _score_with_gemini(job_description: str, resume_text: str) -> float:
    global _quota_exceeded
    if not GEMINI_API_KEY or _quota_exceeded:
        return 50.0

    try:
        import google.generativeai as genai
    except ImportError:
        logger.warning("google-generativeai not installed. pip install google-generativeai")
        return 50.0

    genai.configure(api_key=GEMINI_API_KEY)
    user_content = f"Job description:\n{job_description[:6000]}\n\n"
    user_content += f"Resume (excerpt):\n{resume_text[:4000]}" if resume_text else "No resume provided."

    try:
        try:
            model = genai.GenerativeModel(
                model_name=GEMINI_MODEL,
                system_instruction=SYSTEM_PROMPT,
            )
        except TypeError:
            model = genai.GenerativeModel(model_name=GEMINI_MODEL)
            user_content = f"{SYSTEM_PROMPT}\n\n{user_content}"
        response = model.generate_content(
            user_content,
            generation_config={"max_output_tokens": 16, "temperature": 0.2},
        )
        text = _extract_gemini_text(response).strip()
        if not text:
            # Gemini sometimes returns empty output (e.g., safety/stop); treat as neutral.
            finish_reason = None
            try:
                candidates = getattr(response, "candidates", None) or []
                if candidates:
                    finish_reason = getattr(candidates[0], "finish_reason", None)
            except Exception:
                pass
            logger.warning("Gemini returned empty output. finish_reason=%s", finish_reason)
            return 50.0
        return _parse_score_from_text(text)
    except Exception as e:
        err_str = str(e).lower()
        if (
            "429" in err_str
            or "quota" in err_str
            or "resource exhausted" in err_str
            or "exhausted" in err_str
            or "limit" in err_str
        ):
            _quota_exceeded = True
            logger.warning(
                "Gemini quota/rate limit hit. Check aistudio.google.com usage. Using score 50 for remaining jobs."
            )
        else:
            logger.warning("Gemini score error: %s", e)
        return 50.0


def _score_with_openai(job_description: str, resume_text: str) -> float:
    global _quota_exceeded
    if not OPENAI_API_KEY or _quota_exceeded:
        return 50.0

    from openai import OpenAI

    client = OpenAI(api_key=OPENAI_API_KEY, max_retries=0)
    user_content = f"Job description:\n{job_description[:6000]}\n\n"
    user_content += f"Resume (excerpt):\n{resume_text[:4000]}" if resume_text else "No resume provided."

    try:
        r = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            max_tokens=10,
        )
        text = (r.choices[0].message.content or "").strip()
        return _parse_score_from_text(text)
    except Exception as e:
        err_str = str(e).lower()
        if "401" in err_str or "invalid_api_key" in err_str or "incorrect api key" in err_str:
            _quota_exceeded = True
            logger.warning(
                "OpenAI rejected the API key (401). OpenAI keys start with sk-. "
                "If your key starts with AIza, it is a Google Gemini key — put it in GEMINI_API_KEY in .env "
                "(not OPENAI_API_KEY). Skipping further OpenAI calls."
            )
        elif "429" in err_str or "quota" in err_str or "insufficient_quota" in err_str:
            _quota_exceeded = True
            logger.warning(
                "OpenAI quota exceeded (429). Add billing at platform.openai.com. Using score 50 for remaining jobs."
            )
        else:
            logger.warning("OpenAI score error: %s", e)
        return 50.0


def _effective_provider() -> str:
    if AI_PROVIDER == "gemini":
        return "gemini"
    if AI_PROVIDER == "openai":
        return "openai"
    # auto
    if GEMINI_API_KEY:
        return "gemini"
    if OPENAI_API_KEY:
        return "openai"
    return "none"


def _score_job(job_description: str, resume_text: str) -> float:
    provider = _effective_provider()
    if provider == "gemini":
        return _score_with_gemini(job_description, resume_text)
    if provider == "openai":
        return _score_with_openai(job_description, resume_text)
    logger.warning("No GEMINI_API_KEY or OPENAI_API_KEY; using default score 50")
    return 50.0


def run_filter_agent(threshold: float = 60.0, limit: int = 200) -> List[Tuple[dict, float]]:
    """
    Load unapplied jobs from DB, score each with Gemini (preferred) or OpenAI vs resume.
    Returns list of (job, score) for jobs >= threshold.
    """
    global _quota_exceeded
    _quota_exceeded = False
    database.connect_db()
    resume_text = load_resume_text(RESUME_PATH)
    jobs = database.get_unapplied_jobs(limit=limit)
    if not jobs:
        logger.info("No unapplied jobs to filter.")
        return []

    provider = _effective_provider()
    logger.info("Filter agent using AI provider: %s", provider)

    max_llm = FILTER_MAX_LLM_JOBS if FILTER_MAX_LLM_JOBS > 0 else len(jobs)
    scored: List[Tuple[dict, float]] = []
    for i, job in enumerate(jobs):
        desc = (job.get("description") or "") + " " + (job.get("title") or "")
        if i < max_llm:
            score = _score_job(desc, resume_text)
        else:
            score = 50.0
        if score >= threshold:
            scored.append((job, score))

    scored.sort(key=lambda x: -x[1])
    logger.info("Filter agent: %d jobs above threshold %.1f (of %d)", len(scored), threshold, len(jobs))
    return scored
