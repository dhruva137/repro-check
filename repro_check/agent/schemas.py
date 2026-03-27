"""Pydantic schemas for reproducibility reports and agent state."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FailureType(str, Enum):
    """Types of failures that can occur."""

    DEPENDENCY = "DEPENDENCY"
    MISSING_DATA = "MISSING_DATA"
    MISSING_FILE = "MISSING_FILE"
    CUDA_ERROR = "CUDA_ERROR"
    PYTHON_VERSION = "PYTHON_VERSION"
    IMPORT_ERROR = "IMPORT_ERROR"
    CONFIG_ERROR = "CONFIG_ERROR"
    DEPRECATED_API = "DEPRECATED_API"
    HARDCODED_PATH = "HARDCODED_PATH"
    MEMORY_ERROR = "MEMORY_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    PERMISSION_ERROR = "PERMISSION_ERROR"
    BUILD_TOOL_ERROR = "BUILD_TOOL_ERROR"
    NONE = "NONE"


class ReproScore(str, Enum):
    """Reproducibility score grades."""

    A = "A"  # Runs out of the box
    B = "B"  # Works with minor fixes
    C = "C"  # Significant effort needed
    D = "D"  # Partially broken
    F = "F"  # Completely broken


class CheckResult(BaseModel):
    """Result of a reproducibility check."""

    step: str
    passed: bool
    details: str
    command: Optional[str] = None
    error: Optional[str] = None
    fix_applied: Optional[str] = None


class ReproReport(BaseModel):
    """Complete reproducibility audit report."""

    # Metadata
    repo_url: str
    repo_name: str
    paper_title: Optional[str] = None
    arxiv_id: Optional[str] = None
    audit_date: str = Field(default_factory=lambda: datetime.now().isoformat())

    # Score
    score: ReproScore
    score_explanation: str

    # Checklist
    has_readme: bool
    has_install_instructions: bool
    has_run_instructions: bool
    has_requirements_file: bool
    has_license: bool
    python_version_specified: bool
    dependencies_pinned: bool
    data_available: bool

    # Results
    install_result: CheckResult
    import_result: CheckResult
    run_result: CheckResult

    # Issues
    issues: list[dict] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)

    # Auto-fixes
    auto_fixes_attempted: list[dict] = Field(default_factory=list)
    auto_fixes_successful: list[dict] = Field(default_factory=list)

    # Generated artifacts
    generated_dockerfile: Optional[str] = None
    generated_requirements: Optional[str] = None

    # Metadata
    total_audit_time_seconds: float = 0.0
    tools_used: list[str] = Field(default_factory=list)

    class Config:
        use_enum_values = True


# Optional import for compatibility
from typing import Optional
