"""Repository structure scanning and analysis."""

import itertools
import os
import re
from collections import defaultdict
from pathlib import Path


def scan_repo(repo_path: str) -> dict:
    """
    Scan repository structure without executing anything.
    Returns comprehensive structural analysis.
    """
    repo_path = Path(repo_path)

    if not repo_path.exists():
        raise ValueError(f"Repository path does not exist: {repo_path}")

    # Basic info
    repo_name = repo_path.name
    total_files = 0
    total_size_mb = 0
    languages = defaultdict(int)
    top_level_files = []
    top_level_dirs = []

    # Walk directory
    for root, dirs, files in os.walk(repo_path):
        # Skip hidden and common ignore directories
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ["node_modules", "__pycache__", ".git", "venv", "env", ".env"]]

        for file in files:
            if file.startswith("."):
                continue

            total_files += 1
            file_path = Path(root) / file
            total_size_mb += file_path.stat().st_size / (1024 * 1024)

            # Detect language by extension
            ext = file_path.suffix.lower()
            if ext:
                languages[ext] += 1

        # Top-level items
        if root == str(repo_path):
            top_level_files = [f for f in files if not f.startswith(".")]
            top_level_dirs = [f"{d}/" for d in dirs]

    # Check indicators
    install_indicators = _check_install_indicators(repo_path)
    test_indicators = _check_test_indicators(repo_path)
    data_indicators = _check_data_indicators(repo_path)
    config_indicators = _check_config_indicators(repo_path)

    # Generate tree (first 3 levels)
    tree = _generate_tree(repo_path, max_depth=3)

    # Check red flags
    red_flags = _identify_red_flags(
        repo_path, install_indicators, config_indicators, data_indicators
    )

    return {
        "name": repo_name,
        "path": str(repo_path),
        "structure": {
            "total_files": total_files,
            "total_size_mb": round(total_size_mb, 2),
            "languages": dict(sorted(languages.items(), key=lambda x: x[1], reverse=True)),
            "top_level_files": top_level_files,
            "top_level_dirs": top_level_dirs,
            "tree": tree,
        },
        "has_readme": _find_readme(repo_path) is not None,
        "readme_filename": _find_readme(repo_path),
        "has_license": any((repo_path / name).exists() for name in ["LICENSE", "LICENSE.md", "LICENSE.txt"]),
        "install_indicators": install_indicators,
        "test_indicators": test_indicators,
        "data_indicators": data_indicators,
        "config_indicators": config_indicators,
        "red_flags": red_flags,
    }


def _check_install_indicators(repo_path: Path) -> dict:
    """Check for dependency/installation configuration files."""
    return {
        "requirements_txt": _file_exists_at_levels(repo_path, "requirements.txt"),
        "setup_py": _file_exists_at_levels(repo_path, "setup.py"),
        "setup_cfg": _file_exists_at_levels(repo_path, "setup.cfg"),
        "pyproject_toml": _file_exists_at_levels(repo_path, "pyproject.toml"),
        "environment_yml": _file_exists_at_levels(repo_path, "environment.yml"),
        "dockerfile": _file_exists_at_levels(repo_path, "Dockerfile"),
        "makefile": _file_exists_at_levels(repo_path, "Makefile"),
        "docker_compose": _file_exists_at_levels(repo_path, "docker-compose.yml"),
        "poetry_lock": _file_exists_at_levels(repo_path, "poetry.lock"),
        "pipfile": _file_exists_at_levels(repo_path, "Pipfile"),
    }


def _check_test_indicators(repo_path: Path) -> dict:
    """Check for test infrastructure."""
    has_tests_dir = (repo_path / "tests").exists() or (repo_path / "test").exists()
    has_pytest_config = (repo_path / "pytest.ini").exists() or (repo_path / "pyproject.toml").exists()

    test_files = []
    for test_dir in ["tests", "test"]:
        test_path = repo_path / test_dir
        if test_path.exists():
            test_files.extend([f.name for f in test_path.glob("test_*.py")])

    return {
        "has_tests_dir": has_tests_dir,
        "has_pytest_config": has_pytest_config,
        "test_files": test_files,
    }


def _check_data_indicators(repo_path: Path) -> dict:
    """Check for data directories and scripts."""
    has_data_dir = any((repo_path / d).exists() for d in ["data", "datasets", "dataset"])

    # Check for download scripts
    download_scripts = []
    for py_file in repo_path.glob("*.py"):
        if "download" in py_file.name.lower() or "fetch" in py_file.name.lower():
            download_scripts.append(py_file.name)

    has_download_script = len(download_scripts) > 0

    # Check README for external data references
    readme_file = _find_readme(repo_path)
    references_external_data = False
    if readme_file:
        readme_path = repo_path / readme_file
        if readme_path.exists():
            content = readme_path.read_text(errors="ignore")
            # Look for URLs in README
            if re.search(r"https?://", content):
                references_external_data = True

    # Calculate data size
    total_data_size = 0
    large_files = []
    for root, dirs, files in os.walk(repo_path / "data") if (repo_path / "data").exists() else []:
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for file in files:
            file_path = Path(root) / file
            size = file_path.stat().st_size / (1024 * 1024)
            total_data_size += size
            if size > 50:  # > 50MB
                large_files.append({"name": file, "size_mb": round(size, 2)})

    return {
        "has_data_dir": has_data_dir,
        "has_download_script": has_download_script,
        "references_external_data": references_external_data,
        "total_data_size_mb": round(total_data_size, 2),
        "large_files": large_files,
    }


def _check_config_indicators(repo_path: Path) -> dict:
    """Check for configuration files and patterns."""
    config_files = []
    uses_argparse = False
    uses_hydra = False
    uses_wandb = False
    hardcoded_paths = []

    # Find config files
    for pattern in ["*.yaml", "*.yml", "*.json", "*.toml"]:
        config_files.extend([f.name for f in repo_path.rglob(pattern) if "config" in f.name.lower()])

    # Search Python files for patterns
    for py_file in repo_path.rglob("*.py"):
        if py_file.stat().st_size > 1024 * 1024:  # Skip huge files
            continue
        try:
            content = py_file.read_text(errors="ignore")
        except Exception:
            continue

        # Check for framework usage
        if "import argparse" in content or "from argparse" in content:
            uses_argparse = True
        if "hydra" in content:
            uses_hydra = True
        if "wandb" in content or "import wandb" in content:
            uses_wandb = True

        # Find hardcoded paths
        hardcoded_patterns = [r"/home/\w+.*", r"/mnt/.*", r"C:\\.*", r"/usr/local/.*"]
        for pattern in hardcoded_patterns:
            matches = re.findall(pattern, content)
            hardcoded_paths.extend(matches)

    return {
        "config_files": config_files[:10],  # Limit to 10
        "uses_argparse": uses_argparse,
        "uses_hydra": uses_hydra,
        "uses_wandb": uses_wandb,
        "hardcoded_paths": list(set(hardcoded_paths))[:10],
    }


def _identify_red_flags(
    repo_path: Path,
    install_indicators: dict,
    config_indicators: dict,
    data_indicators: dict,
) -> list:
    """Identify potential issues."""
    flags = []

    # No installation config
    if not any([
        install_indicators["requirements_txt"],
        install_indicators["setup_py"],
        install_indicators["pyproject_toml"],
        install_indicators["environment_yml"],
    ]):
        flags.append("❌ No requirements.txt or equivalent found")

    # Hardcoded paths
    if config_indicators["hardcoded_paths"]:
        flags.append(f"⚠️  Hardcoded absolute paths found ({len(config_indicators['hardcoded_paths'])} paths)")

    # Missing data
    if data_indicators["has_data_dir"]:
        if data_indicators["total_data_size_mb"] < 0.1 and not data_indicators["has_download_script"]:
            flags.append("⚠️  Data directory exists but is empty — likely needs manual download")

    # Check README quality
    readme_file = _find_readme(repo_path)
    if not readme_file:
        flags.append("❌ No README found")

    return flags


def _find_readme(repo_path: Path) -> str | None:
    """Find README file (case-insensitive)."""
    for name in ["README.md", "README.rst", "README.txt", "README"]:
        if (repo_path / name).exists():
            return name
    return None


def _file_exists_at_levels(repo_path: Path, filename: str) -> bool:
    """Check if file exists at root or one level deep."""
    if (repo_path / filename).exists():
        return True
    for subdir in repo_path.iterdir():
        if subdir.is_dir() and not subdir.name.startswith("."):
            if (subdir / filename).exists():
                return True
    return False


def _generate_tree(repo_path: Path, max_depth: int = 3, prefix: str = "", depth: int = 0) -> str:
    """Generate a tree representation of directory structure."""
    if depth >= max_depth:
        return ""

    tree_str = ""
    items = []

    try:
        items = sorted([item for item in repo_path.iterdir() if not item.name.startswith(".")])
    except PermissionError:
        return tree_str

    for i, item in enumerate(items):
        is_last = i == len(items) - 1
        current_prefix = "└── " if is_last else "├── "
        tree_str += prefix + current_prefix + item.name

        if item.is_dir():
            tree_str += "/\n"
            next_prefix = prefix + ("    " if is_last else "│   ")
            tree_str += _generate_tree(item, max_depth, next_prefix, depth + 1)
        else:
            tree_str += "\n"

    return tree_str
