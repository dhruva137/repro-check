"""Fix and optimize requirements files."""

from anthropic import Anthropic
from repro_check.config import settings


async def fix_requirements(
    original_requirements: str,
    build_errors: list[dict],
    dep_analysis: dict,
) -> str:
    """
    Generate a fixed requirements.txt that actually installs.
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Prepare error context
    error_summary = "\n".join(
        [f"- {e.get('error', 'Unknown')}" for e in build_errors[:5]]
    )

    system_prompt = """You are fixing broken requirements.txt files for ML research code.
Generate a working requirements.txt with comments explaining your changes.
Output ONLY the requirements.txt content."""

    user_prompt = f"""Fix this requirements.txt that has installation errors:

Original:
{original_requirements}

Build errors:
{error_summary}

Dependency analysis summary:
- Total deps: {dep_analysis['total_deps']}
- Pinned: {dep_analysis['pinned_deps']}
- Unpinned: {dep_analysis['unpinned_deps']}
- Risk: {dep_analysis['risk_assessment']}

Generate a working requirements.txt with:
1. Comments explaining each fix
2. Compatible version constraints
3. Proper handling of CUDA variants (torch, tensorflow, etc)
4. No invalid package names

Output only the fixed requirements.txt."""

    try:
        response = client.messages.create(
            model=settings.model,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        requirements = response.content[0].text.strip()

        # Clean up markdown if present
        if requirements.startswith("```"):
            requirements = requirements.split("```")[1].strip()
            if requirements.startswith("txt"):
                requirements = requirements[3:].strip()

        return requirements

    except Exception as e:
        print(f"Error fixing requirements: {e}")
        return _default_fixed_requirements(original_requirements)


def _default_fixed_requirements(original: str) -> str:
    """Generate basic fixed requirements."""
    lines = []
    lines.append("# Fixed by repro-check\n")

    for line in original.split("\n"):
        line = line.strip()

        if not line or line.startswith("#"):
            if not line.startswith("#"):
                lines.append(line)
            continue

        # Skip options
        if line.startswith("-"):
            continue

        # Remove CUDA suffixes
        if "+cu" in line:
            line = line.replace("+cu117", "").replace("+cu118", "").replace("+cu119", "")
            line = line.replace("+cu", "").replace("+cpu", "")

        # Fix common package names
        if line.lower().startswith("sklearn"):
            line = "scikit-learn"

        # Add as permissive constraint if no version
        if "==" not in line and ">=" not in line and line:
            # Keep it as-is (likely already has constraint or no version)
            pass

        lines.append(line)

    return "\n".join(lines)
