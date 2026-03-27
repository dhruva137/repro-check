"""Error diagnosis using Claude API."""

import json

from anthropic import Anthropic

from repro_check.config import settings


async def diagnose_error(
    error_output: str,
    command: str,
    repo_context: str,
) -> dict:
    """
    Use Claude to diagnose errors and suggest fixes.
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    system_prompt = """You are an expert at debugging failed ML research code runs.
Analyze the error and classify it, then suggest the most likely fix.
Respond ONLY with valid JSON."""

    user_prompt = f"""Analyze this error from running an ML research repository:

Command: {command}
Error output:
{error_output}

Repository context: {repo_context}

Classify this failure and suggest fixes. Respond with this JSON:
{{
    "failure_type": "DEPENDENCY|MISSING_DATA|MISSING_FILE|CUDA_ERROR|PYTHON_VERSION|IMPORT_ERROR|CONFIG_ERROR|PERMISSION_ERROR|MEMORY_ERROR|NETWORK_ERROR|DEPRECATED_API|BUILD_ERROR|UNKNOWN",
    "root_cause": "specific description of what went wrong",
    "is_fixable_automatically": true/false,
    "suggested_fix": "the command or change that would fix it, or null",
    "severity": "BLOCKING|MAJOR|MINOR",
    "affects_reproducibility": true/false,
    "user_action_required": "what the user needs to do if auto-fix won't work"
}}"""

    try:
        response = client.messages.create(
            model=settings.model,
            max_tokens=1000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        response_text = response.content[0].text

        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            import re

            json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
            else:
                result = _default_diagnosis()

        return _validate_diagnosis(result)

    except Exception as e:
        print(f"Error diagnosing with Claude: {e}")
        return _default_diagnosis()


def _default_diagnosis() -> dict:
    """Return default diagnosis."""
    return {
        "failure_type": "UNKNOWN",
        "root_cause": "Unable to diagnose automatically",
        "is_fixable_automatically": False,
        "suggested_fix": None,
        "severity": "MAJOR",
        "affects_reproducibility": True,
        "user_action_required": "Investigate the error output manually",
    }


def _validate_diagnosis(result: dict) -> dict:
    """Validate and fill defaults in diagnosis."""
    defaults = {
        "failure_type": "UNKNOWN",
        "root_cause": "Unknown error",
        "is_fixable_automatically": False,
        "suggested_fix": None,
        "severity": "MAJOR",
        "affects_reproducibility": True,
        "user_action_required": "Investigate error manually",
    }

    for key, default_value in defaults.items():
        if key not in result:
            result[key] = default_value

    return result
