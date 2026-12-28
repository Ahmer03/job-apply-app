"""Placeholder for future Google Form auto-fill integration.

Planned for Stage 2:
- Open the target Google Form URL (e.g., via Playwright).
- Map fields from data/profile.json and the generated application record
  (name, email, phone, links, tailored summary, CV PDF upload).
- Stop before final submission so the user can review and submit manually.
"""

from pathlib import Path
from typing import Any


def prepare_google_form_submission(
    form_url: str,
    profile: dict[str, Any],
    cv_pdf_path: Path | None = None,
    answers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Prepare and pre-fill a Google Form (not implemented yet)."""
    raise NotImplementedError(
        "Google Form filling is planned for the next stage and is not implemented yet."
    )
