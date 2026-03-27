"""Automatic error fixing."""

from repro_check.sandbox.docker_sandbox import DockerSandbox


async def attempt_auto_fix(
    sandbox: DockerSandbox,
    error_diagnosis: dict,
    dep_analysis: dict,
    repo_path: str,
) -> dict:
    """
    Attempt to automatically fix identified errors.
    """
    failure_type = error_diagnosis.get("failure_type", "UNKNOWN")
    original_error = error_diagnosis.get("root_cause", "")

    # DEPENDENCY fixes
    if failure_type == "DEPENDENCY":
        return await _fix_dependency_error(sandbox, error_diagnosis, dep_analysis)

    # MISSING_DATA fixes
    elif failure_type == "MISSING_DATA":
        return await _fix_missing_data(sandbox, repo_path)

    # PYTHON_VERSION fixes
    elif failure_type == "PYTHON_VERSION":
        return {"success": False, "requires_rebuild": True, "reason": "Requires Docker rebuild"}

    # DEPRECATED_API fixes
    elif failure_type == "DEPRECATED_API":
        return {"success": False, "reason": "Code needs manual update for modern API"}

    # HARDCODED_PATH fixes
    elif failure_type == "HARDCODED_PATH":
        return await _fix_hardcoded_paths(sandbox, repo_path)

    else:
        return {"success": False, "reason": f"Can't auto-fix {failure_type}"}


async def _fix_dependency_error(
    sandbox: DockerSandbox,
    diagnosis: dict,
    dep_analysis: dict,
) -> dict:
    """Fix dependency-related errors."""
    suggested_fix = diagnosis.get("suggested_fix")

    if suggested_fix and "pip install" in suggested_fix:
        result = await sandbox.run_command(suggested_fix)
        if result["exit_code"] == 0:
            return {
                "fix_type": "DEPENDENCY",
                "applied": suggested_fix,
                "success": True,
                "new_output": result["stdout"][:200],
            }

    # Try removing CUDA suffixes
    if "+cu" in diagnosis.get("root_cause", ""):
        fixed_cmd = diagnosis.get("suggested_fix", "").replace("+cu", "").replace("+cpu", "")
        if fixed_cmd:
            result = await sandbox.run_command(fixed_cmd)
            if result["exit_code"] == 0:
                return {
                    "fix_type": "DEPENDENCY",
                    "applied": fixed_cmd,
                    "success": True,
                    "reason": "Removed CUDA suffix for CPU compatibility",
                }

    return {
        "fix_type": "DEPENDENCY",
        "success": False,
        "reason": "Dependency fix not applicable",
    }


async def _fix_missing_data(sandbox: DockerSandbox, repo_path: str) -> dict:
    """Attempt to fix missing data."""
    import os
    from pathlib import Path

    # Look for download scripts
    repo_path_obj = Path(repo_path)
    for script in repo_path_obj.glob("*download*.py"):
        result = await sandbox.run_command(f"python {script.name}", timeout=300)
        if result["exit_code"] == 0:
            return {
                "fix_type": "MISSING_DATA",
                "applied": f"Ran {script.name}",
                "success": True,
            }

    return {
        "fix_type": "MISSING_DATA",
        "success": False,
        "reason": "No automatic data download available",
    }


async def _fix_hardcoded_paths(sandbox: DockerSandbox, repo_path: str) -> dict:
    """Fix hardcoded path issues."""
    import re
    from pathlib import Path

    repo_path_obj = Path(repo_path)
    fixed_count = 0

    # Find files with hardcoded paths
    for py_file in repo_path_obj.glob("**/*.py"):
        try:
            content = py_file.read_text()

            # Replace common hardcoded paths with relative ones
            original = content
            content = re.sub(r"/home/\w+/", "./", content)
            content = re.sub(r"/mnt/", "./data/", content)
            content = re.sub(r"C:\\\\", "./", content)

            if content != original:
                py_file.write_text(content)
                fixed_count += 1

        except Exception:
            pass

    if fixed_count > 0:
        return {
            "fix_type": "HARDCODED_PATH",
            "applied": f"Fixed {fixed_count} files",
            "success": True,
        }

    return {
        "fix_type": "HARDCODED_PATH",
        "success": False,
        "reason": "No hardcoded paths to fix",
    }
