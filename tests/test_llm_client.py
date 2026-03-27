"""Tests for LLM client module."""

import pytest

from repro_check.agent.llm_client import LLMClient


def test_llm_client_ollama_init():
    """Test Ollama client initialization."""
    client = LLMClient(provider="ollama")
    assert client.provider == "ollama"
    assert client.ollama_url == "http://localhost:11434"
    assert client.ollama_model == "orca-mini"


def test_llm_client_claude_init():
    """Test Claude client initialization with empty key."""
    client = LLMClient(provider="claude", api_key="")
    assert client.provider == "claude"


def test_llm_client_invalid_provider():
    """Test that invalid provider raises error."""
    with pytest.raises(ValueError):
        LLMClient(provider="invalid")


def test_format_tools():
    """Test tool formatting."""
    client = LLMClient(provider="ollama")
    tools = [
        {"name": "clone", "description": "Clone a repo"},
        {"name": "scan", "description": "Scan repo structure"},
    ]
    formatted = client._format_tools(tools)
    assert "clone" in formatted
    assert "scan" in formatted
