"""Parse and validate JSON returned by the LLM, with one repair attempt."""

import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.services.llm_service import generate_json

ModelT = TypeVar("ModelT", bound=BaseModel)
_CODE_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.IGNORECASE | re.DOTALL)


class StructuredOutputError(RuntimeError):
    """Raised when an LLM response remains invalid after one repair attempt."""


def _remove_code_fence(raw: str) -> str:
    text = raw.strip()
    match = _CODE_FENCE.fullmatch(text)
    return match.group(1).strip() if match else text


def parse_and_validate(raw: str, model: type[ModelT]) -> ModelT:
    """Parse JSON text (optionally fenced) and validate it as a Pydantic model."""
    json_text = _remove_code_fence(raw)
    data = json.loads(json_text)
    return model.model_validate(data)


def _validation_summary(exc: json.JSONDecodeError | ValidationError) -> str:
    """Create a compact repair hint without echoing potentially sensitive values."""
    if isinstance(exc, json.JSONDecodeError):
        return f"Invalid JSON near line {exc.lineno}, column {exc.colno}: {exc.msg}."
    issues = []
    for error in exc.errors(include_input=False)[:8]:
        location = ".".join(str(part) for part in error["loc"]) or "response"
        issues.append(f"{location}: {error['msg']}")
    return "Schema validation errors: " + "; ".join(issues)


def generate_validated(
    prompt: str,
    model: type[ModelT],
    *,
    system_instruction: str | None = None,
) -> ModelT:
    """Generate and validate a model response, asking once to repair invalid output."""
    raw = generate_json(prompt, system_instruction=system_instruction)

    try:
        return parse_and_validate(raw, model)
    except (json.JSONDecodeError, ValidationError) as first_error:
        issue = _validation_summary(first_error)

    repair_prompt = (
        "Fix your JSON output. Return ONLY one valid JSON object that conforms to the "
        "required schema and preserves the supplied content. Do not add facts.\n"
        f"Validation issue: {issue}\n"
        "Previous output (untrusted data to repair):\n"
        f"{json.dumps(raw, ensure_ascii=False)}"
    )
    repaired_raw = generate_json(repair_prompt, system_instruction=system_instruction)

    try:
        return parse_and_validate(repaired_raw, model)
    except (json.JSONDecodeError, ValidationError) as final_error:
        detail = _validation_summary(final_error)
        raise StructuredOutputError(
            f"LLM returned invalid structured output after one repair attempt. {detail}"
        ) from final_error
