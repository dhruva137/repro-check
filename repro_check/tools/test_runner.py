"""Test and execution running in sandbox."""

from pathlib import Path

from repro_check.sandbox.docker_sandbox import DockerSandbox


async def attempt_run(
    sandbox: DockerSandbox,
    run_commands: list[dict],
    repo_scan: dict,
) -> dict:
    """
    Attempt to run the code in the sandbox.
    
    Args:
        sandbox: Docker sandbox instance
        run_commands: Run commands from README parser
        repo_scan: Repository scan results
    
    Returns:
        {
            success,
            commands_attempted,
            import_test,
            help_test,
            smoke_test
        }
    """
    commands_attempted = []

    # Step 1: Import test
    import_test = await _test_imports(sandbox, repo_scan)

    # Step 2: Help test
    help_test = await _test_help(sandbox, repo_scan)

    # Step 3: Try README run commands
    if run_commands:
        for cmd_info in run_commands:
            cmd = cmd_info.get("command")
            desc = cmd_info.get("description", "")

            # Don't actually run training commands
            if any(skip in cmd for skip in ["train.py", "train ", "--epochs", "--steps"]):
                # Try with minimal args instead
                if "--help" not in cmd and "--version" not in cmd:
                    cmd += " --help"

            result = await sandbox.run_command(cmd, timeout=60)  # 1 min timeout for tests

            commands_attempted.append(
                {
                    "command": cmd,
                    "description": desc,
                    "exit_code": result["exit_code"],
                    "stdout": result["stdout"][:300],
                    "stderr": result["stderr"][:300],
                    "success": result["exit_code"] == 0,
                    "duration_seconds": result["duration_seconds"],
                }
            )

    # Step 4: Smoke test
    smoke_test = await _smoke_test(sandbox, repo_scan)

    # Overall success
    success = import_test.get("success", False) and help_test.get("success", False)

    return {
        "success": success,
        "commands_attempted": commands_attempted,
        "import_test": import_test,
        "help_test": help_test,
        "smoke_test": smoke_test,
    }


async def _test_imports(sandbox: DockerSandbox, repo_scan: dict) -> dict:
    """Test basic imports."""
    # Find main package name
    top_dirs = repo_scan.get("structure", {}).get("top_level_dirs", [])
    main_pkg = None

    for d in top_dirs:
        d = d.rstrip("/")
        if d and not d.startswith(".") and d not in ["scripts", "tests", "test", "docs", "data", "notebooks"]:
            main_pkg = d
            break

    if not main_pkg:
        return {"success": False, "errors": ["Could not identify main package"], "package": None}

    # Try to import
    cmd = f"python -c 'import {main_pkg}; print(\"OK\")'"
    result = await sandbox.run_command(cmd)

    return {
        "success": result["exit_code"] == 0,
        "package": main_pkg,
        "command": cmd,
        "errors": result["stderr"] if result["exit_code"] != 0 else [],
    }


async def _test_help(sandbox: DockerSandbox, repo_scan: dict) -> dict:
    """Test if main scripts have help."""
    top_files = repo_scan.get("structure", {}).get("top_level_files", [])

    main_script = None
    for script in ["train.py", "main.py", "run.py", "demo.py", "inference.py"]:
        if script in top_files:
            main_script = script
            break

    if not main_script:
        return {"success": False, "main_script": None, "arguments": []}

    # Try --help
    cmd = f"python {main_script} --help"
    result = await sandbox.run_command(cmd, timeout=30)

    success = result["exit_code"] == 0

    # Extract arguments from help output
    arguments = []
    if success:
        for line in result["stdout"].split("\n"):
            if line.startswith("  --"):
                arg_name = line.split()[0]
                arguments.append(arg_name)

    return {
        "success": success,
        "main_script": main_script,
        "command": cmd,
        "arguments": arguments,
        "help_output": result["stdout"][:500] if success else "",
    }


async def _smoke_test(sandbox: DockerSandbox, repo_scan: dict) -> dict:
    """Run a minimal smoke test."""
    top_files = repo_scan.get("structure", {}).get("top_level_files", [])

    test_script = None
    for script in ["test.py", "smoke_test.py", "verify.py"]:
        if script in top_files:
            test_script = script
            break

    if test_script:
        cmd = f"python {test_script}"
        result = await sandbox.run_command(cmd, timeout=120)
        return {
            "success": result["exit_code"] == 0,
            "command": cmd,
            "output": result["stdout"][:300],
            "errors": result["stderr"][:300] if result["exit_code"] != 0 else "",
        }

    return {
        "success": False,
        "command": None,
        "reason": "No smoke test script found",
    }
