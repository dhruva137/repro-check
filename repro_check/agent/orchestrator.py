"""ReAct orchestrator for reproducibility audit agent."""

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Any, Optional

from repro_check.agent.llm_client import LLMClient
from repro_check.agent.prompts import SYSTEM_PROMPT
from repro_check.agent.schemas import CheckResult, ReproReport, ReproScore
from repro_check.config import settings
from repro_check.sandbox.docker_sandbox import DockerSandbox
from repro_check.tools import build_runner, error_diagnoser, readme_parser, test_runner
from repro_check.tools.dep_analyzer import analyze_dependencies
from repro_check.tools.env_detector import detect_environment_needs
from repro_check.tools.repo_cloner import clone_repo
from repro_check.tools.repo_scanner import scan_repo

logger = logging.getLogger(__name__)


class ReproCheckAgent:
    """ReAct agent for reproducibility auditing."""

    def __init__(self, api_key: Optional[str] = None, provider: Optional[str] = None):
        """Initialize the agent."""
        self.api_key = api_key or settings.anthropic_api_key
        self.provider = provider or settings.llm_provider
        self.client = LLMClient(provider=self.provider, api_key=self.api_key)
        self.model = settings.model if self.provider == "claude" else settings.ollama_model
        self.max_iterations = settings.max_iterations

        # State tracking
        self.repo_url: Optional[str] = None
        self.repo_path: Optional[str] = None
        self.repo_scan: Optional[dict] = None
        self.readme_parsed: Optional[dict] = None
        self.dep_analysis: Optional[dict] = None
        self.env_detection: Optional[dict] = None
        self.sandbox: Optional[DockerSandbox] = None
        self.build_result: Optional[dict] = None
        self.run_result: Optional[dict] = None
        self.tools_used: list = []
        self.start_time: float = time.time()

    async def run_audit(self, repo_url: str) -> ReproReport:
        """
        Run a complete reproducibility audit on a repository.
        
        Args:
            repo_url: GitHub repository URL
            
        Returns:
            ReproReport with audit findings
        """
        self.repo_url = repo_url
        self.start_time = time.time()

        try:
            # Use Claude to orchestrate the audit
            report = await self._orchestrate_with_claude()
            return report

        except Exception as e:
            logger.error(f"Audit failed: {e}")
            return self._create_failure_report(str(e))

        finally:
            # Cleanup
            if self.sandbox:
                try:
                    await self.sandbox.cleanup()
                except Exception as e:
                    logger.warning(f"Failed to cleanup sandbox: {e}")

    async def _orchestrate_with_claude(self) -> ReproReport:
        """Orchestrate audit using Claude ReAct pattern."""
        
        messages = []
        iteration = 0

        # Initial prompt to Claude
        user_prompt = f"""Please audit this repository for reproducibility:
        
Repository URL: {self.repo_url}

Follow the methodology:
1. Clone and scan the repo
2. Parse README and analyze dependencies
3. Detect environment needs
4. Build Docker sandbox
5. Attempt installation
6. Attempt to run code
7. Generate final report

Use the available tools to complete each step systematically."""

        messages.append({"role": "user", "content": user_prompt})

        # Agentic loop
        while iteration < self.max_iterations:
            iteration += 1
            logger.info(f"Agent iteration {iteration}")

            try:
                # Call LLM with tools
                response = self.client.messages_create(
                    model=self.model,
                    max_tokens=4096,
                    system=SYSTEM_PROMPT,
                    tools=self._get_tool_definitions(),
                    messages=messages,
                )

                # Process response
                if response.stop_reason == "end_turn":
                    # Agent is done, extract report from final message
                    logger.info("Agent completed audit")
                    return await self._extract_report_from_messages(messages)

                elif response.stop_reason == "tool_use":
                    # Execute tools and continue
                    assistant_message = {"role": "assistant", "content": response.content}
                    messages.append(assistant_message)

                    tool_results = await self._execute_tools(response.content)
                    messages.append({"role": "user", "content": tool_results})

                else:
                    logger.warning(f"Unexpected stop reason: {response.stop_reason}")
                    return await self._extract_report_from_messages(messages)

            except Exception as e:
                logger.error(f"Error in agent loop: {e}")
                return self._create_failure_report(str(e))

        logger.warning("Reached max iterations without completion")
        return await self._extract_report_from_messages(messages)

    async def _execute_tools(self, content: list) -> list:
        """Execute Claude tool calls."""
        tool_results = []

        for block in content:
            if block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input

                logger.info(f"Executing tool: {tool_name}")
                self.tools_used.append(tool_name)

                try:
                    result = await self._call_tool(tool_name, tool_input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    })
                except Exception as e:
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps({"error": str(e)}),
                        "is_error": True,
                    })

        return tool_results

    async def _call_tool(self, tool_name: str, tool_input: dict) -> Any:
        """Call a specific tool."""
        
        if tool_name == "clone_repo":
            self.repo_path = await clone_repo(
                url=tool_input.get("url"),
                branch=tool_input.get("branch"),
                commit=tool_input.get("commit"),
                depth=tool_input.get("depth", 1),
            )
            return {"success": True, "path": self.repo_path.get("path")}

        elif tool_name == "scan_repo":
            self.repo_scan = scan_repo(self.repo_path.get("path"))
            return {
                "success": True,
                "total_files": self.repo_scan["structure"]["total_files"],
                "languages": dict(list(self.repo_scan["structure"]["languages"].items())[:5]),
                "red_flags": self.repo_scan["red_flags"][:3],
            }

        elif tool_name == "parse_readme":
            if self.repo_scan and self.repo_scan["readme_filename"]:
                readme_path = self.repo_path["path"] + "/" + self.repo_scan["readme_filename"]
                self.readme_parsed = await readme_parser.parse_readme(readme_path)
                return {
                    "success": True,
                    "description": self.readme_parsed.get("project_description"),
                    "install_steps": len(self.readme_parsed.get("install_steps", [])),
                    "quality_score": self.readme_parsed.get("quality_score"),
                }
            return {"success": False, "error": "No README found"}

        elif tool_name == "analyze_dependencies":
            self.dep_analysis = analyze_dependencies(self.repo_path["path"])
            return {
                "success": True,
                "total_deps": self.dep_analysis["total_deps"],
                "pinned_deps": self.dep_analysis["pinned_deps"],
                "risk_assessment": self.dep_analysis["risk_assessment"],
            }

        elif tool_name == "detect_environment":
            self.env_detection = detect_environment_needs(
                self.repo_scan,
                self.dep_analysis,
                self.readme_parsed or {},
            )
            return {
                "success": True,
                "python_version": self.env_detection["python_version"],
                "needs_gpu": self.env_detection["needs_gpu"],
                "base_image": self.env_detection["base_docker_image"],
            }

        elif tool_name == "build_sandbox":
            try:
                self.sandbox = DockerSandbox(
                    repo_path=self.repo_path["path"],
                    base_image=self.env_detection["base_docker_image"],
                    memory_limit=settings.docker_memory_limit,
                    cpu_count=settings.docker_cpu_count,
                    timeout=settings.docker_timeout,
                )
                container_id = await self.sandbox.create()
                return {"success": True, "container_id": container_id}
            except Exception as e:
                return {"success": False, "error": str(e)}

        elif tool_name == "attempt_install":
            self.build_result = await build_runner.attempt_build(
                self.sandbox,
                self.readme_parsed.get("install_steps", []) if self.readme_parsed else [],
                self.dep_analysis,
            )
            return {
                "success": self.build_result["success"],
                "steps": len(self.build_result["steps_attempted"]),
                "failure_point": self.build_result["failure_point"],
            }

        elif tool_name == "attempt_run":
            self.run_result = await test_runner.attempt_run(
                self.sandbox,
                self.readme_parsed.get("run_commands", []) if self.readme_parsed else [],
                self.repo_scan,
            )
            return {
                "success": self.run_result["success"],
                "import_test_passed": self.run_result["import_test"].get("success", False),
                "help_test_passed": self.run_result["help_test"].get("success", False),
            }

        elif tool_name == "diagnose_error":
            diagnosis = await error_diagnoser.diagnose_error(
                error_output=tool_input.get("error_output", ""),
                command=tool_input.get("command", ""),
                repo_context=tool_input.get("repo_context", ""),
            )
            return diagnosis

        elif tool_name == "generate_report":
            return await self._generate_final_report()

        else:
            return {"error": f"Unknown tool: {tool_name}"}

    def _get_tool_definitions(self) -> list:
        """Get tool definitions for Claude."""
        return [
            {
                "name": "clone_repo",
                "description": "Clone a git repository",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Repository URL"},
                        "branch": {"type": "string", "description": "Optional branch name"},
                        "commit": {"type": "string", "description": "Optional commit hash"},
                        "depth": {"type": "integer", "description": "Clone depth (default 1)"},
                    },
                    "required": ["url"],
                },
            },
            {
                "name": "scan_repo",
                "description": "Analyze repository structure",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "repo_path": {"type": "string", "description": "Path to repository"},
                    },
                    "required": [],
                },
            },
            {
                "name": "parse_readme",
                "description": "Parse README using LLM",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "analyze_dependencies",
                "description": "Analyze dependency files",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "detect_environment",
                "description": "Detect environment requirements",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "build_sandbox",
                "description": "Create Docker sandbox",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "attempt_install",
                "description": "Attempt to install dependencies",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "attempt_run",
                "description": "Attempt to run the code",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
            {
                "name": "diagnose_error",
                "description": "Diagnose a command failure",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "error_output": {"type": "string", "description": "Error message"},
                        "command": {"type": "string", "description": "Command that failed"},
                        "repo_context": {"type": "string", "description": "Repository context"},
                    },
                    "required": ["error_output", "command"],
                },
            },
            {
                "name": "generate_report",
                "description": "Generate final reproducibility report",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
        ]

    async def _generate_final_report(self) -> dict:
        """Generate the final reproducibility report."""
        
        # Determine score
        score = self._calculate_score()

        # Collect issues
        issues = self._collect_issues()

        # Create report
        report = ReproReport(
            repo_url=self.repo_url,
            repo_name=self.repo_url.split("/")[-1],
            score=score,
            score_explanation=self._explain_score(score),
            has_readme=bool(self.repo_scan and self.repo_scan.get("readme_filename")),
            has_install_instructions=bool(self.readme_parsed and len(self.readme_parsed.get("install_steps", [])) > 0),
            has_run_instructions=bool(self.readme_parsed and len(self.readme_parsed.get("run_commands", [])) > 0),
            has_requirements_file=bool(self.repo_scan and any(self.repo_scan.get("install_indicators", {}).values())),
            has_license=bool(self.repo_scan and self.repo_scan.get("has_license")),
            python_version_specified=bool(self.readme_parsed and self.readme_parsed.get("python_version")),
            dependencies_pinned=bool(self.dep_analysis and self.dep_analysis["pinned_deps"] > self.dep_analysis["unpinned_deps"]),
            data_available=not any("data" in flag.lower() for flag in self.repo_scan.get("red_flags", [])),
            install_result=CheckResult(
                step="install",
                passed=self.build_result.get("success", False) if self.build_result else False,
                details=self.build_result.get("failure_point", "Not run") or "Success",
            ),
            import_result=CheckResult(
                step="import",
                passed=self.run_result.get("import_test", {}).get("success", False) if self.run_result else False,
                details="Main package imports successfully",
            ),
            run_result=CheckResult(
                step="run",
                passed=self.run_result.get("success", False) if self.run_result else False,
                details="Code execution test passed",
            ),
            issues=issues,
            red_flags=self.repo_scan.get("red_flags", []) if self.repo_scan else [],
            total_audit_time_seconds=time.time() - self.start_time,
            tools_used=list(set(self.tools_used)),
        )

        return json.loads(report.model_dump_json())

    def _calculate_score(self) -> str:
        """Calculate reproducibility score."""
        
        install_ok = self.build_result and self.build_result.get("success", False)
        run_ok = self.run_result and self.run_result.get("success", False)
        readme_quality = self.readme_parsed.get("quality_score", 0) if self.readme_parsed else 0
        has_red_flags = bool(self.repo_scan and self.repo_scan.get("red_flags"))

        if install_ok and run_ok and readme_quality >= 7 and not has_red_flags:
            return ReproScore.A
        elif install_ok and run_ok:
            return ReproScore.B
        elif install_ok or run_ok:
            return ReproScore.C
        elif self.build_result or self.run_result:
            return ReproScore.D
        else:
            return ReproScore.F

    def _explain_score(self, score: ReproScore) -> str:
        """Explain the reproducibility score."""
        explanations = {
            ReproScore.A: "Runs perfectly out of the box with no modifications needed",
            ReproScore.B: "Works with minor fixes that take less than 5 minutes",
            ReproScore.C: "Requires significant effort to get running (30-60 minutes)",
            ReproScore.D: "Partially broken - some components work, others don't",
            ReproScore.F: "Completely broken - won't install or run",
        }
        return explanations.get(score, "Unknown")

    def _collect_issues(self) -> list:
        """Collect all issues found."""
        issues = []

        if self.repo_scan:
            issues.extend(
                [{"type": "red_flag", "severity": "MAJOR", "description": flag}
                 for flag in self.repo_scan.get("red_flags", [])[:3]]
            )

        if self.dep_analysis:
            for reason in self.dep_analysis.get("risk_reasons", [])[:2]:
                issues.append({"type": "dependency", "severity": "MAJOR", "description": reason})

        if self.build_result and not self.build_result.get("success"):
            issues.append({
                "type": "installation",
                "severity": "BLOCKING",
                "description": self.build_result.get("failure_point", "Installation failed"),
            })

        return issues

    def _create_failure_report(self, error: str) -> ReproReport:
        """Create a minimal failure report."""
        return ReproReport(
            repo_url=self.repo_url or "unknown",
            repo_name=self.repo_url.split("/")[-1] if self.repo_url else "unknown",
            score=ReproScore.F,
            score_explanation=f"Audit failed: {error}",
            has_readme=False,
            has_install_instructions=False,
            has_run_instructions=False,
            has_requirements_file=False,
            has_license=False,
            python_version_specified=False,
            dependencies_pinned=False,
            data_available=False,
            install_result=CheckResult(step="install", passed=False, details=error),
            import_result=CheckResult(step="import", passed=False, details="Not attempted"),
            run_result=CheckResult(step="run", passed=False, details="Not attempted"),
            total_audit_time_seconds=time.time() - self.start_time,
        )

    async def _extract_report_from_messages(self, messages: list) -> ReproReport:
        """Extract report from conversation messages."""
        # Try to find generated report in messages
        for msg in reversed(messages):
            if isinstance(msg.get("content"), list):
                for block in msg["content"]:
                    if hasattr(block, "text") and "report" in block.text.lower():
                        # Found report reference, generate it
                        return await self._generate_final_report()

        # Default to generated report
        return await self._generate_final_report()
