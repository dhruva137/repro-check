"""Configuration management with pydantic-settings."""

import tempfile
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration."""

    # API Keys
    anthropic_api_key: str = ""
    github_token: str = ""

    # LLM Configuration
    llm_provider: str = "ollama"  # "claude" or "ollama"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama2"  # or "neural-chat", "mistral", etc.
    model: str = "claude-sonnet-4-20250514"  # Used only for Claude

    # Paths
    temp_dir: str = str(Path(tempfile.gettempdir()) / "repro-check")
    data_dir: str = "./data"
    reports_dir: str = "./reports"

    # Docker
    docker_timeout: int = 600  # 10 minutes per command
    docker_memory_limit: str = "4g"
    docker_cpu_count: int = 2
    docker_network_mode: str = "bridge"

    # Execution
    cpu_only: bool = True
    verbose: bool = False
    auto_fix: bool = True
    max_iterations: int = 25

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
