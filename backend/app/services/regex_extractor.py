import json
import re
from functools import lru_cache
from pathlib import Path
from app.models.resume import RegexBaseline

_SKILLS_PATH = Path(__file__).resolve().parent / "skills_list.json"

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,5}\)\s?|\d{2,5})(?:[\s.-]?\d{2,5}){1,3}(?!\w)"
)
_DATE_RANGE_RE = re.compile(r"^\d{4}\s*[-–—]\s*\d{4}$")
_LINKEDIN_GITHUB_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[A-Za-z0-9_.-]+/?|github\.com/[A-Za-z0-9_.-]+/?)",
    re.IGNORECASE,
)
_GENERIC_URL_RE = re.compile(r"https?://[^\s<>()\"']+", re.IGNORECASE)

# Single-letter skills like "C" and "R" require uppercase matching to avoid prose false positives.
_CASE_SENSITIVE_SKILLS = {"C", "R"}


@lru_cache(maxsize=1)
def _load_skill_patterns() -> list[tuple[str, re.Pattern[str]]]:
    """Load skills_list.json once and compile boundary-aware regex patterns."""
    skills: list[str] = json.loads(_SKILLS_PATH.read_text(encoding="utf-8"))
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for skill in skills:
        escaped = re.escape(skill)
        pattern_str = rf"(?<![A-Za-z0-9+#.]){escaped}(?![A-Za-z0-9+#.])"
        flags = 0 if skill in _CASE_SENSITIVE_SKILLS else re.IGNORECASE
        compiled.append((skill, re.compile(pattern_str, flags)))
    return compiled


def extract_email(text: str) -> str | None:
    """Return the first email address found in text, or None."""
    match = _EMAIL_RE.search(text)
    return match.group(0) if match else None


def extract_phone(text: str) -> str | None:
    """Return the first plausible phone number found in text, or None."""
    for match in _PHONE_RE.finditer(text):
        candidate = match.group(0).strip()
        if _DATE_RANGE_RE.match(candidate):
            continue
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return candidate
    return None


def extract_links(text: str) -> list[str]:
    """Extract deduplicated LinkedIn, GitHub, and HTTP(S) profile URLs."""
    seen: set[str] = set()
    links: list[str] = []

    def _add(raw_url: str) -> None:
        cleaned = raw_url.rstrip(".,;:)")
        if not cleaned.lower().startswith(("http://", "https://")):
            cleaned = f"https://{cleaned}"
        key = cleaned.lower().rstrip("/")
        if key not in seen:
            seen.add(key)
            links.append(cleaned)

    for match in _LINKEDIN_GITHUB_RE.finditer(text):
        _add(match.group(0))
    for match in _GENERIC_URL_RE.finditer(text):
        _add(match.group(0))

    return links


def extract_skills(text: str) -> list[str]:
    """Match curated skills from skills_list.json against resume text."""
    found: list[str] = []
    for canonical_name, pattern in _load_skill_patterns():
        if pattern.search(text):
            found.append(canonical_name)
    return found


def extract_baseline(text: str) -> RegexBaseline:
    """Run deterministic regex + skills dictionary extraction on resume text."""
    return RegexBaseline(
        email=extract_email(text),
        phone=extract_phone(text),
        links=extract_links(text),
        skills_found=extract_skills(text),
    )
