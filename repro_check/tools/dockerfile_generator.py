"""Dockerfile generation and optimization."""

import json
from anthropic import Anthropic
from repro_check.config import settings


async def generate_dockerfile(
    repo_scan: dict,
    dep_analysis: dict,
    env_detection: dict,
    readme_parsed: dict,
    build_result: dict,
) -> str:
    """
    Generate a working Dockerfile based on all collected evidence.
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Prepare context summary
    context = f"""
Repository: {repo_scan.get('name', 'unknown')}
- Total files: {repo_scan['structure']['total_files']}
- Languages: {repo_scan['structure']['languages']}
- Install indicators: {repo_scan['install_indicators']}

Environment needs:
- Python: {env_detection['python_version']}
- Package manager: {env_detection['package_manager']}
- GPU required: {env_detection['needs_gpu']}
- Base image: {env_detection['base_docker_image']}

Dependencies:
- Total: {dep_analysis['total_deps']}
- Pinned: {dep_analysis['pinned_deps']}
- Risk: {dep_analysis['risk_assessment']}

Build history:
- Success: {build_result.get('success', False)}
- Steps: {len(build_result.get('steps_attempted', []))}
"""

    system_prompt = """You are an expert Docker engineer.
Generate a Dockerfile that will successfully build and run this ML research repository.
Output ONLY the Dockerfile content, no explanation."""

    user_prompt = f"""Create a working Dockerfile for this ML research repo:

{context}

Requirements:
1. Use the appropriate base image
2. Install all necessary system dependencies
3. Install Python dependencies with working versions
4. Copy the repo into /workspace
5. Include helpful comments
6. Set PYTHONUNBUFFERED=1
7. Handle both CPU and GPU gracefully (use ARG if needed)

Output only the Dockerfile."""

    try:
        response = client.messages.create(
            model=settings.model,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        dockerfile = response.content[0].text

        # Clean up markdown code blocks if present
        if dockerfile.startswith("```"):
            dockerfile = dockerfile.split("```")[1]
            if dockerfile.startswith("dockerfile"):
                dockerfile = dockerfile[10:]
        dockerfile = dockerfile.strip()

        return dockerfile

    except Exception as e:
        print(f"Error generating Dockerfile: {e}")
        return _default_dockerfile(env_detection)


def _default_dockerfile(env_detection: dict) -> str:
    """Generate a basic fallback Dockerfile."""
    base_image = env_detection["base_docker_image"]
    python_version = env_detection["python_version"]

    if "nvidia/cuda" in base_image:
        template = f"""FROM {base_image}

RUN apt-get update && apt-get install -y --no-install-recommends \\
    python{python_version} python{python_version}-dev python3-pip \\
    git wget curl build-essential && \\
    ln -s /usr/bin/python{python_version} /usr/bin/python && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV CUDA_HOME=/usr/local/cuda
ENV PATH=$CUDA_HOME/bin:$PATH

RUN pip install --upgrade pip setuptools wheel

# Install dependencies
RUN pip install -r requirements.txt 2>/dev/null || pip install -e . 2>/dev/null || echo "Install may need manual review"

CMD ["python", "-c", "print('Ready')"]
"""
    else:
        template = f"""FROM {base_image}

RUN apt-get update && apt-get install -y --no-install-recommends \\
    git wget curl build-essential && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN pip install --upgrade pip setuptools wheel

# Install dependencies
RUN pip install -r requirements.txt 2>/dev/null || pip install -e . 2>/dev/null || echo "Install may need manual review"

CMD ["python", "-c", "print('Ready')"]
"""

    return template
