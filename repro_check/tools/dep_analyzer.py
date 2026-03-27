"""Dependency analysis from multiple sources."""

import ast
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional

import tomli
import yaml


def analyze_dependencies(repo_path: str) -> dict:
    """
    Parse all dependency files found in the repo and analyze them.
    """
    repo_path = Path(repo_path)

    if not repo_path.exists():
        raise ValueError(f"Repository path does not exist: {repo_path}")

    all_dependencies = {}
    dep_files_found = []
    python_version_constraint = None
    cuda_deps = []
    conflicts = []
    deprecated_packages = []
    system_deps = []

    # Check requirements.txt
    if (repo_path / "requirements.txt").exists():
        deps = _parse_requirements_txt(repo_path / "requirements.txt")
        all_dependencies.update(deps)
        dep_files_found.append("requirements.txt")

    # Check setup.py
    if (repo_path / "setup.py").exists():
        deps, python_ver = _parse_setup_py(repo_path / "setup.py")
        all_dependencies.update(deps)
        dep_files_found.append("setup.py")
        if python_ver:
            python_version_constraint = python_ver

    # Check pyproject.toml
    if (repo_path / "pyproject.toml").exists():
        deps, python_ver = _parse_pyproject_toml(repo_path / "pyproject.toml")
        all_dependencies.update(deps)
        dep_files_found.append("pyproject.toml")
        if python_ver:
            python_version_constraint = python_ver

    # Check environment.yml (conda)
    if (repo_path / "environment.yml").exists():
        deps = _parse_conda_env(repo_path / "environment.yml")
        all_dependencies.update(deps)
        dep_files_found.append("environment.yml")

    # Check Pipfile
    if (repo_path / "Pipfile").exists():
        deps = _parse_pipfile(repo_path / "Pipfile")
        all_dependencies.update(deps)
        dep_files_found.append("Pipfile")

    # Identify CUDA deps and deprecated packages
    for pkg_name, dep_info in all_dependencies.items():
        if any(cuda_pkg in pkg_name.lower() for cuda_pkg in ["cuda", "torch", "tensorflow-gpu", "cupy"]):
            cuda_deps.append(f"{pkg_name}")
        if pkg_name in ["sklearn"]:
            deprecated_packages.append({"original": pkg_name, "correct": "scikit-learn"})

    # Check for conflicts
    conflicts = _identify_conflicts(all_dependencies)

    # Count pinned vs unpinned
    pinned_deps = sum(1 for d in all_dependencies.values() if d.get("is_pinned"))
    unpinned_deps = len(all_dependencies) - pinned_deps

    # Determine risk level
    risk_assessment = _assess_risk(all_dependencies, unpinned_deps, len(conflicts), len(deprecated_packages))

    risk_reasons = []
    if unpinned_deps > 0:
        risk_reasons.append(f"{unpinned_deps} unpinned dependencies may install incompatible versions")
    if len(deprecated_packages) > 0:
        risk_reasons.append(f"{len(deprecated_packages)} deprecated packages found")
    if len(conflicts) > 0:
        risk_reasons.append(f"{len(conflicts)} version conflicts detected")

    return {
        "dep_files_found": dep_files_found,
        "total_deps": len(all_dependencies),
        "pinned_deps": pinned_deps,
        "unpinned_deps": unpinned_deps,
        "dependencies": list(all_dependencies.values()),
        "python_version_constraint": python_version_constraint,
        "cuda_deps": cuda_deps,
        "conflicts": conflicts,
        "deprecated_packages": deprecated_packages,
        "system_deps": system_deps,
        "risk_assessment": risk_assessment,
        "risk_reasons": risk_reasons,
    }


def _parse_requirements_txt(req_file: Path) -> dict:
    """Parse requirements.txt file."""
    deps = {}

    try:
        content = req_file.read_text(errors="ignore")
    except Exception:
        return deps

    for line in content.split("\n"):
        line = line.strip()

        # Skip comments and empty lines
        if not line or line.startswith("#"):
            continue

        # Parse requirement
        dep = _parse_requirement_line(line)
        if dep:
            deps[dep["name"]] = dep

    return deps


def _parse_requirement_line(line: str) -> Optional[dict]:
    """Parse a single requirement line."""
    # Skip options
    if line.startswith("-"):
        return None

    # Split on common version specifiers
    name = None
    version = None

    for sep in ["==", ">=", "<=", ">", "<", "~=", "!="]:
        if sep in line:
            parts = line.split(sep, 1)
            name = parts[0].strip()
            version = sep + parts[1].strip()
            break

    if not name and line:
        name = line.strip()
        version = None

    if not name:
        return None

    # Clean up name (remove extras like [extra])
    name = re.sub(r"\[.*\]", "", name).strip()

    return {
        "name": name,
        "specified_version": version,
        "is_pinned": version is not None and version.startswith("=="),
        "source_file": "requirements.txt",
        "is_available": True,  # We'd check PyPI here in a real impl
        "latest_version": None,
        "version_gap": None,
    }


def _parse_setup_py(setup_file: Path) -> tuple[dict, Optional[str]]:
    """Parse setup.py file."""
    deps = {}
    python_version = None

    try:
        content = setup_file.read_text(errors="ignore")
    except Exception:
        return deps, python_version

    # Look for install_requires
    match = re.search(r"install_requires\s*=\s*\[(.*?)\]", content, re.DOTALL)
    if match:
        req_str = match.group(1)
        for line in req_str.split(","):
            line = line.strip().strip('"').strip("'")
            if line:
                dep = _parse_requirement_line(line)
                if dep:
                    dep["source_file"] = "setup.py"
                    deps[dep["name"]] = dep

    # Look for python_requires
    py_match = re.search(r"python_requires\s*=\s*['\"]([^'\"]+)['\"]", content)
    if py_match:
        python_version = py_match.group(1)

    return deps, python_version


def _parse_pyproject_toml(toml_file: Path) -> tuple[dict, Optional[str]]:
    """Parse pyproject.toml file."""
    deps = {}
    python_version = None

    try:
        with open(toml_file, "rb") as f:
            data = tomli.load(f)
    except Exception:
        return deps, python_version

    # Check project.dependencies
    if "project" in data and "dependencies" in data["project"]:
        for req in data["project"]["dependencies"]:
            dep = _parse_requirement_line(req)
            if dep:
                dep["source_file"] = "pyproject.toml"
                deps[dep["name"]] = dep

    # Check poetry dependencies
    if "tool" in data and "poetry" in data["tool"] and "dependencies" in data["tool"]["poetry"]:
        for name, spec in data["tool"]["poetry"]["dependencies"].items():
            if name == "python":
                python_version = str(spec)
            else:
                version = str(spec) if spec != "*" else None
                deps[name] = {
                    "name": name,
                    "specified_version": version,
                    "is_pinned": version and version.startswith("="),
                    "source_file": "pyproject.toml",
                    "is_available": True,
                    "latest_version": None,
                    "version_gap": None,
                }

    # Check requires-python
    if "project" in data and "requires-python" in data["project"]:
        python_version = data["project"]["requires-python"]

    return deps, python_version


def _parse_conda_env(env_file: Path) -> dict:
    """Parse conda environment.yml file."""
    deps = {}

    try:
        with open(env_file, "r") as f:
            data = yaml.safe_load(f)
    except Exception:
        return deps

    if not data:
        return deps

    # Parse dependencies
    for dep in data.get("dependencies", []):
        if isinstance(dep, str):
            # Could be pip or conda dep
            dep = _parse_requirement_line(dep)
            if dep:
                dep["source_file"] = "environment.yml"
                deps[dep["name"]] = dep

    # Parse pip dependencies
    if "dependencies" in data:
        for item in data.get("dependencies", []):
            if isinstance(item, dict) and "pip" in item:
                for pip_dep in item["pip"]:
                    dep = _parse_requirement_line(pip_dep)
                    if dep:
                        dep["source_file"] = "environment.yml (pip)"
                        deps[dep["name"]] = dep

    return deps


def _parse_pipfile(pipfile: Path) -> dict:
    """Parse Pipfile (poetry/pipenv)."""
    deps = {}

    try:
        # Pipfile is TOML
        with open(pipfile, "rb") as f:
            data = tomli.load(f)
    except Exception:
        return deps

    if "packages" in data:
        for name, spec in data["packages"].items():
            version = str(spec) if spec != "*" else None
            deps[name] = {
                "name": name,
                "specified_version": version,
                "is_pinned": version and "==" in version,
                "source_file": "Pipfile",
                "is_available": True,
                "latest_version": None,
                "version_gap": None,
            }

    return deps


def _identify_conflicts(all_dependencies: dict) -> list:
    """Identify version conflicts (same package with different versions)."""
    conflicts = []
    # In this simple impl, we assume one version per package name
    # In reality, we'd track source files and detect mismatches
    return conflicts


def _assess_risk(all_dependencies: dict, unpinned_count: int, conflict_count: int, deprecated_count: int) -> str:
    """Assess overall dependency risk level."""
    total_deps = len(all_dependencies)

    if total_deps == 0:
        return "LOW"

    unpinned_ratio = unpinned_count / total_deps

    if unpinned_ratio > 0.5 or conflict_count > 3 or deprecated_count > 0:
        return "CRITICAL"
    elif unpinned_ratio > 0.3 or conflict_count > 1:
        return "HIGH"
    elif unpinned_ratio > 0.1:
        return "MEDIUM"

    return "LOW"
