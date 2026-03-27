"""README parsing using LLM (Claude or Ollama)."""

import json
import logging
import re
from pathlib import Path

from repro_check.agent.llm_client import LLMClient
from repro_check.config import settings

logger = logging.getLogger(__name__)


async def parse_readme(readme_path: str) -> dict:
    """
    Use LLM to parse README and extract structured info.
    """
    readme_path = Path(readme_path)

    if not readme_path.exists():
        raise ValueError(f"README file not found: {readme_path}")

    # Read README content (first 5000 chars)
    readme_content = readme_path.read_text(errors="ignore")[:5000]

    if not readme_content:
        return _empty_parse_result()

    # Create LLM client (uses configured provider)
    client = LLMClient(provider=settings.llm_provider)

    system_prompt = """You are parsing a README from a research paper's code repository.
Extract structured information about how to set up and run this code.

Respond ONLY with valid JSON, no other text."""

    user_prompt = f"""README (first 5000 chars):
{readme_content}

Extract and respond with this JSON structure:
{{
    "project_description": "one sentence description",
    "install_steps": [
        {{"step": 1, "command": "command to run", "description": "what it does"}}
    ],
    "run_commands": [
        {{"command": "python train.py", "description": "trains the model"}}
    ],
    "python_version": "3.8+ or specific version or null",
    "cuda_required": false,
    "cuda_version": null,
    "estimated_gpu_memory_gb": null,
    "quality_score": 5
}}"""

    try:
        response = client.messages_create(
            model=settings.ollama_model if settings.llm_provider == "ollama" else settings.model,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        # Extract text from response
        response_text = ""
        for block in response.content:
            if hasattr(block, "type") and block.type == "text":
                response_text = block.text
                break
            elif isinstance(block, str):
                response_text = block
                break

        if not response_text:
            logger.warning("No response text from LLM")
            return _empty_parse_result()

        # Parse JSON response
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            # Try to extract JSON if surrounded by other text
            json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
            else:
                logger.warning("Could not parse JSON from response")
                return _empty_parse_result()

        # Validate and fill defaults
        result = _validate_parse_result(result)
        return result

    except Exception as e:
        logger.warning(f"Error parsing README with LLM: {e}")
        return _empty_parse_result()


def _empty_parse_result() -> dict:
    """Return empty parse result."""
    return {
        "project_description": "Unable to parse",
        "install_steps": [],
        "run_commands": [],
        "python_version": None,
        "cuda_required": False,
        "cuda_version": None,
        "estimated_gpu_memory_gb": None,
        "datasets_needed": [],
        "pretrained_models_needed": [],
        "environment_type": "unknown",
        "missing_info": ["README could not be parsed"],
        "quality_score": 0,
    }


def _validate_parse_result(result: dict) -> dict:
    """Validate and fill in defaults for parse result."""
    defaults = {
        "project_description": "Unknown",
        "install_steps": [],
        "run_commands": [],
        "python_version": None,
        "cuda_required": False,
        "cuda_version": None,
        "estimated_gpu_memory_gb": None,
        "datasets_needed": [],
        "pretrained_models_needed": [],
        "environment_type": "unknown",
        "missing_info": [],
        "quality_score": 0,
    }

    for key, default_value in defaults.items():
        if key not in result:
            result[key] = default_value
        elif result[key] is None:
            result[key] = default_value

    # Ensure quality_score is between 0-10
    if isinstance(result["quality_score"], int):
        result["quality_score"] = max(0, min(10, result["quality_score"]))

    return result
