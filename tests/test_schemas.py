"""Tests for agent schemas."""

import pytest

from repro_check.agent.schemas import CheckResult, ReproReport, ReproScore, FailureType


def test_repro_score_enum():
    """Test ReproScore enum values."""
    assert ReproScore.A == "A"
    assert ReproScore.B == "B"
    assert ReproScore.C == "C"
    assert ReproScore.D == "D"
    assert ReproScore.F == "F"


def test_failure_type_enum():
    """Test FailureType enum."""
    assert FailureType.DEPENDENCY == "DEPENDENCY"
    assert FailureType.CUDA_ERROR == "CUDA_ERROR"
    assert FailureType.IMPORT_ERROR == "IMPORT_ERROR"


def test_check_result_creation():
    """Test CheckResult creation."""
    result = CheckResult(
        step="dependency_analysis",
        passed=True,
        details="All dependencies pinned",
        command="pip freeze"
    )
    assert result.passed is True
    assert "dependency" in result.step


def test_check_result_with_error():
    """Test CheckResult with error."""
    result = CheckResult(
        step="install",
        passed=False,
        details="Installation failed",
        error="ModuleNotFoundError: No module named 'torch'",
        fix_applied="pip install torch"
    )
    assert result.passed is False
    assert result.error is not None


def test_repro_report_creation():
    """Test ReproReport creation."""
    report = ReproReport(
        repo_url="https://github.com/test/repo",
        repo_name="test-repo",
        paper_title="Test Paper",
        score=ReproScore.B,
        score_explanation="Works with minor fixes",
        has_readme=True,
        has_install_instructions=True,
        has_run_instructions=True,
        has_requirements_file=True,
        has_license=False,
        python_version_specified=True,
        dependencies_pinned=True,
        data_available=True,
        install_result=CheckResult(
            step="install",
            passed=True,
            details="Installed successfully"
        ),
        import_result=CheckResult(
            step="import",
            passed=True,
            details="Imports work"
        ),
        run_result=CheckResult(
            step="run",
            passed=True,
            details="Code runs"
        )
    )
    assert report.repo_url == "https://github.com/test/repo"
    assert report.score == ReproScore.B

