"""Environment detection and requirements synthesis."""

import re


def detect_environment_needs(
    repo_scan: dict,
    dep_analysis: dict,
    readme_parsed: dict,
) -> dict:
    """
    Synthesize info from all sources to determine environment requirements.
    """
    python_version = _determine_python_version(dep_analysis, readme_parsed)
    package_manager = _determine_package_manager(dep_analysis)
    needs_gpu = _detect_gpu_needs(readme_parsed, dep_analysis)
    cuda_version = _detect_cuda_version(readme_parsed, dep_analysis)
    base_docker_image = _select_base_image(python_version, needs_gpu, cuda_version)

    estimates = _estimate_resources(readme_parsed, dep_analysis)
    system_packages = _identify_system_packages(dep_analysis, repo_scan)
    can_run_cpu_only = _check_cpu_compatibility(dep_analysis, needs_gpu)

    dockerfile_recommendation = _generate_dockerfile_skeleton(
        python_version,
        package_manager,
        base_docker_image,
        system_packages,
        needs_gpu,
        cuda_version,
    )

    return {
        "python_version": python_version,
        "package_manager": package_manager,
        "needs_gpu": needs_gpu,
        "cuda_version": cuda_version,
        "base_docker_image": base_docker_image,
        "estimated_ram_gb": estimates["ram_gb"],
        "estimated_disk_gb": estimates["disk_gb"],
        "estimated_gpu_memory_gb": estimates["gpu_memory_gb"],
        "system_packages": system_packages,
        "can_run_cpu_only": can_run_cpu_only,
        "dockerfile_recommendation": dockerfile_recommendation,
    }


def _determine_python_version(dep_analysis: dict, readme_parsed: dict) -> str:
    """Determine the best Python version to use."""
    # Try README first
    if readme_parsed.get("python_version"):
        py_ver = readme_parsed["python_version"]
        # Extract version number
        match = re.search(r"3\.\d+", str(py_ver))
        if match:
            return match.group()

    # Try from dependencies
    if dep_analysis.get("python_version_constraint"):
        constraint = dep_analysis["python_version_constraint"]
        match = re.search(r"3\.\d+", constraint)
        if match:
            return match.group()

    # Default to Python 3.10
    return "3.10"


def _determine_package_manager(dep_analysis: dict) -> str:
    """Determine preferred package manager."""
    files = dep_analysis.get("dep_files_found", [])

    if "environment.yml" in files:
        return "conda"
    elif "poetry.lock" in files or "Pipfile" in files:
        return "poetry"
    else:
        return "pip"


def _detect_gpu_needs(readme_parsed: dict, dep_analysis: dict) -> bool:
    """Detect if GPU is actually required."""
    # Check if CUDA is explicitly required in README
    if readme_parsed.get("cuda_required"):
        return True

    # Check if CUDA deps are present
    cuda_deps = dep_analysis.get("cuda_deps", [])
    if any("gpu" in str(dep).lower() for dep in cuda_deps):
        return True

    return False


def _detect_cuda_version(readme_parsed: dict, dep_analysis: dict) -> str | None:
    """Detect CUDA version requirement."""
    if readme_parsed.get("cuda_version"):
        return readme_parsed["cuda_version"]

    # Look in dependency strings for CUDA version
    for dep in dep_analysis.get("cuda_deps", []):
        match = re.search(r"cu(\d{3})", str(dep))
        if match:
            version_str = match.group(1)
            # Convert cu117 -> 11.7
            if len(version_str) == 3:
                return f"{version_str[0]}.{version_str[1:]}"

    return None


def _select_base_image(python_version: str, needs_gpu: bool, cuda_version: str | None) -> str:
    """Select appropriate Docker base image."""
    if needs_gpu and cuda_version:
        # nvidia/cuda images are like cuda:11.7.1-devel-ubuntu22.04
        return f"nvidia/cuda:{cuda_version}.1-devel-ubuntu22.04"
    elif needs_gpu:
        # Default to latest CUDA
        return "nvidia/cuda:12.1.0-devel-ubuntu22.04"
    else:
        # Python-only image
        return f"python:{python_version}-slim"


def _estimate_resources(readme_parsed: dict, dep_analysis: dict) -> dict:
    """Estimate computational resource requirements."""
    ram_gb = readme_parsed.get("estimated_gpu_memory_gb", 8)
    if not ram_gb:
        ram_gb = 8

    # Estimate disk based on dependencies
    disk_gb = 10
    if dep_analysis.get("cuda_deps"):
        disk_gb = max(disk_gb, 20)  # CUDA + dependencies need space

    gpu_memory_gb = readme_parsed.get("estimated_gpu_memory_gb")
    if not gpu_memory_gb:
        gpu_memory_gb = None

    return {
        "ram_gb": int(ram_gb),
        "disk_gb": disk_gb,
        "gpu_memory_gb": gpu_memory_gb,
    }


def _identify_system_packages(dep_analysis: dict, repo_scan: dict) -> list:
    """Identify system-level packages needed."""
    packages = ["git", "wget", "curl", "build-essential"]

    # Check for specific needs
    languages = repo_scan.get("structure", {}).get("languages", {})

    # Check for C++ files
    if ".cpp" in languages or ".cc" in languages or ".h" in languages:
        packages.extend(["g++", "cmake"])

    # Check for CUDA needs
    if dep_analysis.get("cuda_deps"):
        packages.extend(["nvidia-cuda-toolkit"])

    return list(set(packages))


def _check_cpu_compatibility(dep_analysis: dict, needs_gpu: bool) -> bool:
    """Check if code can run on CPU only."""
    if not needs_gpu:
        return True

    # Even if GPU is recommended, torch can often run on CPU
    cuda_deps = dep_analysis.get("cuda_deps", [])
    if any("torch" in str(dep) for dep in cuda_deps):
        return True  # PyTorch supports CPU

    return False


def _generate_dockerfile_skeleton(
    python_version: str,
    package_manager: str,
    base_image: str,
    system_packages: list,
    needs_gpu: bool,
    cuda_version: str | None,
) -> str:
    """Generate a skeleton Dockerfile."""
    packages_str = " ".join(system_packages)

    if "nvidia/cuda" in base_image:
        # CUDA-based image
        dockerfile = f"""FROM {base_image}

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \\
    {packages_str} \\
    python{python_version} python{python_version}-dev python3-pip && \\
    ln -s /usr/bin/python{python_version} /usr/bin/python && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

# Install dependencies (to be filled in)
RUN pip install --no-cache-dir -U pip setuptools wheel

ENV PYTHONUNBUFFERED=1
ENV CUDA_VISIBLE_DEVICES=0

CMD ["python", "-c", "print('Container ready')"]
"""
    elif package_manager == "conda":
        dockerfile = f"""FROM continuumio/miniconda3:latest

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \\
    {packages_str} && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

# Conda dependencies and pip packages (to be filled in)
RUN conda clean -afy

ENV PYTHONUNBUFFERED=1

CMD ["python", "-c", "print('Container ready')"]
"""
    else:
        # Regular Python image
        dockerfile = f"""FROM {base_image}

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \\
    {packages_str} && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

# Install dependencies (to be filled in)
RUN pip install --no-cache-dir -U pip setuptools wheel

ENV PYTHONUNBUFFERED=1

CMD ["python", "-c", "print('Container ready')"]
"""

    return dockerfile
