"""Tests for configuration module."""

import pytest

from repro_check.config import Settings


def test_settings_defaults():
    """Test default settings."""
    settings = Settings()
    assert settings.llm_provider == "ollama"
    assert settings.ollama_url == "http://localhost:11434"
    assert settings.ollama_model == "orca-mini"
    assert settings.cpu_only is True
    assert settings.max_iterations == 25


def test_settings_docker_config():
    """Test Docker configuration."""
    settings = Settings()
    assert settings.docker_timeout == 600
    assert settings.docker_memory_limit == "4g"
    assert settings.docker_cpu_count == 2
    assert settings.docker_network_mode == "bridge"


def test_settings_paths():
    """Test path settings."""
    settings = Settings()
    assert "repro-check" in settings.temp_dir
    assert settings.data_dir == "./data"
    assert settings.reports_dir == "./reports"
