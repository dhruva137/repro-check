# repro-check: Automated Reproducibility Auditor

> ⚠️ **Status: Work in Progress** — Core pipeline is partially implemented. Not yet fully functional end-to-end. Contributions welcome!

An AI agent that automatically audits ML research code repositories to determine if they actually run out of the box. This tool bridges the gap between "Papers With Code" (which tracks *if* code exists) and verifying that it actually *works*.

## What is repro-check?

**repro-check is NOT a code generator.** Other tools like Paper2Code and RePro generate code from papers. Instead, repro-check is an **automated artifact evaluator** that:

1. ✅ **Clones** existing repositories published by paper authors
2. ✅ **Analyzes** structure, dependencies, and environment requirements
3. ✅ **Tests** if code builds and runs in an isolated Docker sandbox
4. ✅ **Diagnoses** failures with AI-powered error analysis
5. ✅ **Auto-fixes** common issues (version conflicts, hardcoded paths, etc)
6. ✅ **Generates** a reproducibility report with letter grades (A-F)

## Features

**Reproducibility Scoring**
- **A**: Runs out of the box with no modifications
- **B**: Works with minor fixes (< 5 min effort)
- **C**: Significant effort needed (data, versions, config)
- **D**: Partially broken (some scripts work, others don't)
- **F**: Completely broken

**AI-Powered**
- Uses Claude to parse READMEs and extract setup instructions
- Diagnoses error root causes automatically
- Suggests fixes based on dependency analysis

**Sandboxed Execution**
- Tests in Docker containers to avoid system pollution
- CPU-only by default, GPU detection available
- Resource limits (memory, timeout) configurable

**Automatic Fixes**
- Detects and fixes version conflicts
- Handles CUDA variant mismatches for PyTorch/TensorFlow
- Fixes hardcoded paths
- Generates working requirements.txt

**Comprehensive Reports**
- Markdown reports with detailed findings
- JSON export for integration
- SVG badges for READMEs

## Installation

### Prerequisites
- Python 3.11+
- Docker
- Anthropic API key (get one at [console.anthropic.com](https://console.anthropic.com))

### Install

```bash
# Clone the repository
git clone https://github.com/dhruva137/repro-check.git
cd repro-check

# Install dependencies
pip install -e ".[dev]"

# Set up environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

## Quick Start

### Run an audit

```bash
repro-check audit https://github.com/karpathy/nanoGPT --output report.md
```

### Quick scan (no Docker)

```bash
repro-check scan https://github.com/karpathy/nanoGPT
```

### Generate a Dockerfile

```bash
repro-check dockerfile https://github.com/karpathy/nanoGPT --output Dockerfile
```

### Create an SVG badge

```bash
repro-check badge https://github.com/karpathy/nanoGPT --output badge.svg
```

## Example Report

See [EXAMPLE_REPORT.md](EXAMPLE_REPORT.md) for a full example report.

## Architecture

```
repro-check/
├── tools/                 # Analysis & execution tools
│   ├── repo_cloner       # Git cloning
│   ├── repo_scanner      # Structure analysis
│   ├── readme_parser     # README extraction (Claude)
│   ├── dep_analyzer      # Dependency analysis
│   ├── env_detector      # Environment requirements
│   ├── build_runner      # Install orchestration
│   ├── test_runner       # Test execution
│   ├── error_diagnoser   # Error analysis (Claude)
│   ├── auto_fixer        # Automatic fixes
│   └── report_writer     # Report generation
│
├── sandbox/               # Docker management
│   ├── docker_sandbox    # Container lifecycle
│   └── templates/        # Dockerfile templates
│
├── agent/                # AI orchestration
│   ├── orchestrator      # ReAct agent loop
│   ├── prompts          # System prompts
│   └── schemas          # Pydantic models
│
└── main.py              # CLI interface
```

## How It Works

### 1. Repository Analysis

```python
# Scan structure
repro_scan = scan_repo(repo_path)
# Returns: file count, languages, install indicators, red flags, etc

# Parse README
readme_info = parse_readme(readme_path)  # Uses Claude
# Returns: install steps, run commands, Python version, CUDA needs, etc

# Analyze dependencies
deps = analyze_dependencies(repo_path)
# Returns: all dependencies, version constraints, conflicts, risk level
```

### 2. Environment Detection

```python
# Synthesize environment requirements
env = detect_environment_needs(repo_scan, deps, readme_info)
# Returns: Python version, package manager, GPU needs, base Docker image
```

### 3. Docker Sandbox Testing

```python
# Create isolated sandbox
sandbox = DockerSandbox(repo_path, base_image=env.base_docker_image)
await sandbox.create()

# Test installation
build_result = await attempt_build(sandbox, install_steps, deps)

# Test execution
run_result = await attempt_run(sandbox, run_commands, repo_scan)

# Cleanup
await sandbox.cleanup()
```

### 4. Error Diagnosis & Fixes

```python
# Diagnose failures
diagnosis = await diagnose_error(error_output, command, repo_context)
# Returns: failure type, root cause, suggested fix, severity, etc

# Apply auto-fixes
fix_result = await auto_fix(sandbox, diagnosis, deps, repo_path)
```

### 5. Report Generation

```python
report = generate_report(all_findings)
# Letter grade (A-F) based on:
# - Did install succeed?
# - Did code run?
# - README quality
# - Red flags found
```

## Development

### Run tests

```bash
pytest tests/
```

### Run full pipeline test

```bash
python scripts/test_pipeline.py
```

### Audit famous repositories

```bash
python scripts/audit_famous_repos.py
```

This generates a reproducibility leaderboard for well-known ML papers.

## Self-Hosting

### Docker Compose

```bash
docker-compose up
# Web UI available at http://localhost:8080
# API available at http://localhost:8000
```

### Environment Variables

```bash
LLM_PROVIDER=ollama              # or claude
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=orca-mini          # or neural-chat, mistral, llama2
ANTHROPIC_API_KEY=sk-ant-...    # only if using Claude
DOCKER_TIMEOUT=600              # seconds per command
DOCKER_MEMORY_LIMIT=4g
CPU_ONLY=true                   # skip GPU tests
AUTO_FIX=true                   # attempt auto-fixes
```

## Limitations

- **Large datasets**: Repos requiring 100GB+ data won't download automatically
- **GPU testing**: Requires GPU access in container (not tested by default)
- **Cloud APIs**: Repos using proprietary APIs (AWS, GCP) won't work without credentials
- **Build time**: Some repos take 30+ minutes to build
- **System dependencies**: Can't install all C++ libraries automatically

## API Usage

```python
from repro_check.agent.orchestrator import ReproCheckAgent

agent = ReproCheckAgent(api_key="your-key")
report = await agent.run_audit("https://github.com/karpathy/nanoGPT")

print(f"Score: {report.score}")
print(f"Issues: {report.issues}")
```

## Roadmap

**Completed (v0.1.0)**
- [x] Repository analysis (scanning, structure detection)
- [x] Dependency parsing (requirements.txt, setup.py, pyproject.toml, etc)
- [x] Environment detection (Python version, package managers)
- [x] CLI interface with 4 commands (audit, scan, dockerfile, badge)
- [x] Web UI with model switching
- [x] REST API endpoints
- [x] Comprehensive test suite (12+ unit tests)
- [x] Ollama integration (free, local LLM support)
- [x] Configuration management
- [x] Documentation (README, guides, API docs)

**In Progress (v0.2.0)**
- [ ] Docker sandbox testing (container building and execution)
- [ ] Error diagnosis with Claude/Ollama
- [ ] Auto-fixing capabilities
- [ ] Full end-to-end audit workflow
- [ ] Batch auditing script

**Planned (v0.3.0+)**
- [ ] GitHub Actions workflow integration
- [ ] Database for audit history
- [ ] Comparison/leaderboard views
- [ ] Support for non-Python projects (Julia, R, etc)
- [ ] Performance optimization
- [ ] Enhanced error recovery

## Contributing

Contributions welcome! Areas for improvement:
- Docker sandbox implementation
- Error diagnosis and fixing
- Support for non-Python projects
- GitHub Actions integration
- Performance optimization
- Test coverage expansion

## Scope: What This Tool Does NOT Do

- ❌ **Does not generate code** — see Paper2Code or RePro
- ❌ **Does not verify correctness** — can't re-run entire papers
- ❌ **Does not handle very large downloads** — 100GB+ datasets
- ❌ **Does not manage cloud credentials** — can't run cloud-dependent code
- ❌ **Does not support non-Python** — focused on Python ML papers

## Reproducibility Crisis

According to recent surveys:
- Only ~15-20% of published ML papers include code
- Of those that do, ~50% don't run without modification
- Most common issues: missing dependencies, hardcoded paths, missing data, CUDA version mismatches

**repro-check helps quantify and improve this.**

## Related Work

- **Paper2Code** (Apr 2025): Generates code FROM papers
- **RePro** (Aug 2025): Reflective code generation from papers
- **PaperBench** (OpenAI, 2025): Benchmark for evaluating AI code replication
- **MLRC**: Manual reproducibility challenge at conferences
- **Papers With Code**: Tracks if code exists (but not if it works)

## License

MIT

## Citation

```bibtex
@software{repro-check-2026,
  title={repro-check: Automated Reproducibility Auditor},
  author={Dhruva Gowda},
  url={https://github.com/dhruva137/repro-check},
  year={2026}
}
```

---

Built to fix the reproducibility crisis in ML research.
