"""Build and dependency installation in sandbox."""

import asyncio
from typing import Optional

from repro_check.sandbox.docker_sandbox import DockerSandbox


async def attempt_build(
    sandbox: DockerSandbox,
    install_steps: list[dict],
    dep_analysis: dict,
) -> dict:
    """
    Attempt to install dependencies in the sandbox.
    
    Args:
        sandbox: Docker sandbox instance
        install_steps: Install steps from README parser
        dep_analysis: Dependency analysis results
    
    Returns:
        {
            success,
            steps_attempted,
            installed_packages,
            total_time_seconds,
            failure_point,
            auto_fix_attempted,
            auto_fix_details,
            auto_fix_success
        }
    """
    import time

    start_time = time.time()
    steps_attempted = []
    auto_fix_attempted = False
    auto_fix_details = ""
    auto_fix_success = False

    # If README has install steps, try them first
    if install_steps:
        for step_info in install_steps:
            command = step_info.get("command")
            description = step_info.get("description", "")

            step_result = await sandbox.run_command(command)

            steps_attempted.append(
                {
                    "command": command,
                    "description": description,
                    "exit_code": step_result["exit_code"],
                    "duration_seconds": step_result["duration_seconds"],
                    "stdout": step_result["stdout"][:500],  # Truncate
                    "stderr": step_result["stderr"][:500],
                    "success": step_result["exit_code"] == 0,
                }
            )

            # If this step failed and it's a pip install, try to auto-fix
            if step_result["exit_code"] != 0 and "pip install" in command:
                auto_fix_attempted = True
                # Try removing version pins
                fixed_command = command.replace("==", ">=").replace("~=", ">=")
                if fixed_command != command:
                    auto_fix_details = "Removed version pins and retried"
                    fixed_result = await sandbox.run_command(fixed_command)
                    if fixed_result["exit_code"] == 0:
                        auto_fix_success = True
                        steps_attempted.append(
                            {
                                "command": fixed_command,
                                "description": "Auto-fix: relaxed version constraints",
                                "exit_code": fixed_result["exit_code"],
                                "duration_seconds": fixed_result["duration_seconds"],
                                "stdout": fixed_result["stdout"][:500],
                                "stderr": fixed_result["stderr"][:500],
                                "success": True,
                            }
                        )
    else:
        # Auto-detect install steps
        detected_steps = await _detect_install_steps(sandbox, dep_analysis)
        steps_attempted.extend(detected_steps)

    # Get installed packages
    installed_packages = await sandbox.get_installed_packages()

    # Determine overall success
    success = len(steps_attempted) > 0 and steps_attempted[-1].get("success", False)
    failure_point = None
    for step in steps_attempted:
        if not step.get("success", False):
            failure_point = f"step: {step['command']}"
            break

    total_time = time.time() - start_time

    return {
        "success": success,
        "steps_attempted": steps_attempted,
        "installed_packages": installed_packages,
        "total_time_seconds": round(total_time, 2),
        "failure_point": failure_point,
        "auto_fix_attempted": auto_fix_attempted,
        "auto_fix_details": auto_fix_details,
        "auto_fix_success": auto_fix_success,
    }


async def _detect_install_steps(sandbox: DockerSandbox, dep_analysis: dict) -> list:
    """Auto-detect and execute install steps."""
    steps = []
    dep_files = dep_analysis.get("dep_files_found", [])

    # Try requirements.txt first
    if "requirements.txt" in dep_files:
        cmd = "pip install -r requirements.txt"
        result = await sandbox.run_command(cmd)
        steps.append(
            {
                "command": cmd,
                "description": "Install from requirements.txt",
                "exit_code": result["exit_code"],
                "duration_seconds": result["duration_seconds"],
                "stdout": result["stdout"][:500],
                "stderr": result["stderr"][:500],
                "success": result["exit_code"] == 0,
            }
        )
        if result["exit_code"] == 0:
            return steps

    # Try setup.py
    if "setup.py" in dep_files:
        cmd = "pip install -e ."
        result = await sandbox.run_command(cmd)
        steps.append(
            {
                "command": cmd,
                "description": "Install with setup.py",
                "exit_code": result["exit_code"],
                "duration_seconds": result["duration_seconds"],
                "stdout": result["stdout"][:500],
                "stderr": result["stderr"][:500],
                "success": result["exit_code"] == 0,
            }
        )
        if result["exit_code"] == 0:
            return steps

    # Try pyproject.toml
    if "pyproject.toml" in dep_files:
        cmd = "pip install -e ."
        result = await sandbox.run_command(cmd)
        steps.append(
            {
                "command": cmd,
                "description": "Install with pyproject.toml",
                "exit_code": result["exit_code"],
                "duration_seconds": result["duration_seconds"],
                "stdout": result["stdout"][:500],
                "stderr": result["stderr"][:500],
                "success": result["exit_code"] == 0,
            }
        )
        if result["exit_code"] == 0:
            return steps

    # Try conda environment
    if "environment.yml" in dep_files:
        cmd = "conda env create -f environment.yml"
        result = await sandbox.run_command(cmd)
        steps.append(
            {
                "command": cmd,
                "description": "Create conda environment",
                "exit_code": result["exit_code"],
                "duration_seconds": result["duration_seconds"],
                "stdout": result["stdout"][:500],
                "stderr": result["stderr"][:500],
                "success": result["exit_code"] == 0,
            }
        )

    return steps
