"""Unified LLM client supporting both Claude and Ollama."""

import logging
from typing import Optional

import httpx
from anthropic import Anthropic

from repro_check.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified interface for Claude and Ollama."""

    def __init__(self, provider: Optional[str] = None, api_key: Optional[str] = None):
        """Initialize LLM client."""
        self.provider = provider or settings.llm_provider
        self.api_key = api_key or settings.anthropic_api_key

        if self.provider == "claude":
            self.client = Anthropic(api_key=self.api_key)
        elif self.provider == "ollama":
            self.ollama_url = settings.ollama_url
            self.ollama_model = settings.ollama_model
            logger.info(f"Using Ollama at {self.ollama_url} with model {self.ollama_model}")
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    def messages_create(self, model: str = None, **kwargs):
        """
        Create a message using the configured LLM provider.
        
        For Claude: uses self.client.messages.create()
        For Ollama: sends request to Ollama API with compatible format
        """
        if self.provider == "claude":
            return self.client.messages.create(model=model or settings.model, **kwargs)
        elif self.provider == "ollama":
            return self._ollama_messages_create(model=model, **kwargs)

    def _ollama_messages_create(self, model: str = None, **kwargs):
        """Call Ollama API with Claude-compatible parameters."""
        model = model or self.ollama_model

        # Convert Claude format to Ollama format
        messages = kwargs.get("messages", [])
        system = kwargs.get("system", "")
        max_tokens = kwargs.get("max_tokens", 2048)
        tools = kwargs.get("tools", [])

        try:
            with httpx.Client(timeout=300) as client:
                # Build Ollama request
                ollama_messages = []
                if system:
                    ollama_messages.append({"role": "system", "content": system})

                for msg in messages:
                    content = msg.get("content", "")
                    # Handle tool use responses
                    if isinstance(content, list):
                        # Convert tool blocks to text for Ollama
                        text_content = self._format_tool_blocks(content)
                        ollama_messages.append({"role": msg["role"], "content": text_content})
                    else:
                        ollama_messages.append({"role": msg["role"], "content": content})

                # Add tools description to system prompt if available
                if tools:
                    tools_desc = self._format_tools(tools)
                    if ollama_messages and ollama_messages[0]["role"] == "system":
                        ollama_messages[0]["content"] += f"\n\nAvailable tools:\n{tools_desc}"
                    else:
                        ollama_messages.insert(0, {"role": "system", "content": f"Available tools:\n{tools_desc}"})

                # Call Ollama
                response = client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": model,
                        "messages": ollama_messages,
                        "stream": False,
                        "options": {
                            "num_predict": max_tokens,
                        }
                    }
                )
                response.raise_for_status()
                data = response.json()

                # Convert Ollama response to Claude-like format
                return OllamaResponseAdapter(data)

        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise

    def _format_tools(self, tools: list) -> str:
        """Format tool definitions as text for Ollama."""
        formatted = []
        for tool in tools:
            formatted.append(f"- {tool.get('name', 'unknown')}: {tool.get('description', 'No description')}")
        return "\n".join(formatted)

    def _format_tool_blocks(self, content: list) -> str:
        """Convert tool blocks to text for Ollama."""
        text_parts = []
        for block in content:
            if hasattr(block, "type"):
                if block.type == "text":
                    text_parts.append(block.text)
                elif block.type == "tool_use":
                    text_parts.append(f"[Using tool: {block.name} with input: {block.input}]")
            else:
                text_parts.append(str(block))
        return "\n".join(text_parts)


class OllamaResponseAdapter:
    """Adapter to make Ollama response look like Claude response."""

    def __init__(self, ollama_response: dict):
        """Initialize adapter with Ollama response."""
        self.ollama_response = ollama_response
        self.stop_reason = "end_turn"  # Ollama doesn't have tool_use, so always end_turn

        # Create content blocks
        self.content = []
        message_content = ollama_response.get("message", {}).get("content", "")

        if message_content:
            # Try to parse tool use from response
            if "[Using tool:" in message_content:
                # Extract tool calls if present
                self._parse_tool_calls(message_content)
            else:
                # Regular text response
                self.content.append(TextBlock(message_content))

    def _parse_tool_calls(self, content: str) -> None:
        """Parse tool calls from Ollama response (best effort)."""
        # Simple heuristic: if response mentions a tool, wrap it as text
        # Full tool_use would require more sophisticated parsing
        self.content.append(TextBlock(content))

    def __repr__(self):
        return f"OllamaResponseAdapter(stop_reason={self.stop_reason})"


class TextBlock:
    """Text block adapter."""

    def __init__(self, text: str):
        """Initialize text block."""
        self.type = "text"
        self.text = text


class ToolUseBlock:
    """Tool use block adapter."""

    def __init__(self, id: str, name: str, input: dict):
        """Initialize tool use block."""
        self.type = "tool_use"
        self.id = id
        self.name = name
        self.input = input
