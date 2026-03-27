# Quick Start Guide for repro-check

## Setup (5 minutes)

### 1. Install Dependencies

```bash
cd repro-check

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"
```

### 2. Configure API Key

```bash
# Copy example config
cp .env.example .env

# Edit .env and add your Anthropic API key
# Get one at https://console.anthropic.com/account/api-keys
nano .env  # or use your preferred editor
```

### 3. Verify Docker

```bash
docker --version
# Should show: Docker version XX.XX.XX
```

## Usage Examples

### Basic Audit

```bash
# Audit a repository and save report
repro-check audit https://github.com/karpathy/nanoGPT --output report.md

# View the report
cat report.md
```

### Quick Scan (no Docker)

```bash
# Fast analysis without running code in Docker
repro-check scan https://github.com/karpathy/nanoGPT
```

### Generate Dockerfile

```bash
# Create a working Dockerfile for the project
repro-check dockerfile https://github.com/hf/transformers --output Dockerfile.generated
```

### Create Badge

```bash
# Generate an SVG badge for README
repro-check badge https://github.com/karpathy/nanoGPT --output badge.svg

# Embed in README:
# ![repro-check](badge.svg)
```

## Project Structure

```
repro-check/
├── repro_check/
│   ├── __init__.py
│   ├── main.py                 # CLI entry point (Typer)
│   ├── config.py               # Settings management
│   │
│   ├── tools/                  # Analysis & execution tools
│   │   ├── repo_cloner.py      # Clone repos
│   │   ├── repo_scanner.py     # Structure analysis
│   │   ├── readme_parser.py    # README extraction (Claude)
│   │   ├── dep_analyzer.py     # Dependency analysis
│   │   ├── env_detector.py     # Environment requirements
│   │   ├── build_runner.py     # Installation
│   │   ├── test_runner.py      # Code execution tests
│   │   ├── error_diagnoser.py  # Error diagnosis (Claude)
│   │   ├── auto_fixer.py       # Automatic fixes
│   │   ├── dockerfile_generator.py
│   │   ├── requirements_fixer.py
│   │   └── report_writer.py    # Report generation
│   │
│   ├── sandbox/                # Docker management
│   │   ├── docker_sandbox.py   # Container lifecycle
│   │   └── templates/
│   │       ├── python_cpu.dockerfile
│   │       ├── python_gpu.dockerfile
│   │       └── conda.dockerfile
│   │
│   └── agent/                  # AI orchestration
│       ├── orchestrator.py     # ReAct agent (Claude)
│       ├── prompts.py          # System prompts
│       └── schemas.py          # Pydantic models
│
├── scripts/
│   ├── test_pipeline.py        # Pipeline test
│   └── audit_famous_repos.py   # Batch auditor
│
├── tests/
│   └── fixtures/
│
├── pyproject.toml              # Dependencies
├── .env.example                # Config template
├── Dockerfile                  # Application container
├── docker-compose.yml          # Deployment
└── README.md                   # Full documentation
```

## What Each Tool Does

### Analysis Tools (no side effects)

```python
# Scan repository structure
repo_scan = scan_repo(repo_path)
# → languages, red flags, install indicators, file tree

# Parse README with Claude
readme_info = parse_readme(readme_path)
# → install steps, run commands, Python version, CUDA needs

# Analyze dependencies
deps = analyze_dependencies(repo_path)
# → versions, conflicts, risk level, pinning status

# Detect environment needs
env = detect_environment_needs(repo_scan, deps, readme_info)
# → Python version, package manager, base Docker image
```

### Sandbox Tools (isolated execution)

```python
# Create Docker sandbox
sandbox = DockerSandbox(repo_path, base_image="python:3.10-slim")
await sandbox.create()

# Run command
result = await sandbox.run_command("pip install -r requirements.txt")
# → exit_code, stdout, stderr, duration

# Get installed packages
packages = await sandbox.get_installed_packages()

# Cleanup
await sandbox.cleanup()
```

### AI Tools (with Claude)

```python
# Parse README intelligently
readme = await parse_readme(readme_path)

# Diagnose errors
diagnosis = await diagnose_error(error_output, command, context)
# → failure type, root cause, suggested fix

# Generate Dockerfile
dockerfile = await generate_dockerfile(scan, deps, env, readme, build_result)

# Fix requirements
fixed_reqs = await fix_requirements(original_reqs, errors, deps)
```

## Testing

### Test the Full Pipeline

```bash
python scripts/test_pipeline.py
```

This clones nanoGPT, scans it, and analyzes it (doesn't require Docker for analysis tools).

### Audit Famous Repos

```bash
python scripts/audit_famous_repos.py
```

Generates a reproducibility leaderboard for well-known ML papers.

## Example Output

When you run an audit, you get:

**Console Output:**
```
repro-check — Automated Reproducibility Audit

Repository: karpathy/nanoGPT

📊 Key Metrics
┌─────────────────────┬─────────────┐
│ Metric              │ Value       │
├─────────────────────┼─────────────┤
│ Score               │ B           │
│ Install             │ ✅          │
│ Import              │ ✅          │
│ Run                 │ ✅          │
│ Audit Time          │ 45.2s       │
└─────────────────────┴─────────────┘
```

**Markdown Report** (if saved):
```markdown
# Reproducibility Report

## 📦 nanoGPT

**Score: B** — Works with minor fixes

✅ What Works
- README is clear and structured
- Dependencies mostly pinned
- Main scripts import successfully

⚠️ Issues Found
| # | Type | Description |
| 1 | DEPENDENCY | numpy unpinned |
| 2 | MINOR | No GPU config for single-GPU |
```

## Configuration

Edit `.env` to customize:

```bash
# API
ANTHROPIC_API_KEY=sk-ant-...

# Docker
DOCKER_TIMEOUT=600              # seconds per command
DOCKER_MEMORY_LIMIT=4g
DOCKER_CPU_COUNT=2

# Execution
CPU_ONLY=true                   # skip GPU tests
VERBOSE=false                   # show all tool calls
AUTO_FIX=true                   # attempt auto-fixes

# Model
MODEL=claude-sonnet-4-20250514
```

## Performance Tips

- **Shallow clone**: Uses `--depth 1` by default (faster)
- **CPU-only testing**: Skips GPU setup by default
- **Docker reuse**: Can reuse layers between audits
- **Parallel**: Could batch audit multiple repos (not implemented yet)

## Troubleshooting

### Docker Not Found
```
Error: Failed to connect to Docker daemon
```
**Fix**: Install Docker or ensure Docker daemon is running

### API Key Invalid
```
Error: Unauthorized
```
**Fix**: Check your `.env` file has correct `ANTHROPIC_API_KEY`

### Memory Limits Exceeded
```
Error: Out of memory
```
**Fix**: Increase `DOCKER_MEMORY_LIMIT` in `.env`

### Command Timeout
```
Error: Command execution timed out
```
**Fix**: Increase `DOCKER_TIMEOUT` for large builds

## Next Steps

1. **Run a test audit**: `repro-check audit https://github.com/karpathy/nanoGPT`
2. **Check the report**: Look at generated markdown report
3. **Try different repos**: Test on other projects
4. **Customize**: Edit prompts in `repro_check/agent/prompts.py`
5. **Extend**: Add more diagnosis tools to `repro_check/tools/`

## Advanced Usage

### Access the Agent Directly

```python
from repro_check.agent.orchestrator import ReproCheckAgent
import asyncio

async def main():
    agent = ReproCheckAgent(api_key="your-key")
    report = await agent.run_audit("https://github.com/karpathy/nanoGPT")
    print(f"Score: {report.score}")
    print(f"Issues: {report.issues}")

asyncio.run(main())
```

### Custom Analysis Script

```python
from repro_check.tools import repo_cloner, repo_scanner, dep_analyzer
import asyncio

async def analyze(repo_url):
    # Clone
    result = await repo_cloner.clone_repo(repo_url)
    repo_path = result["path"]
    
    # Scan
    scan = repo_scanner.scan_repo(repo_path)
    print(f"Total files: {scan['structure']['total_files']}")
    
    # Dependencies
    deps = dep_analyzer.analyze_dependencies(repo_path)
    print(f"Risk: {deps['risk_assessment']}")

asyncio.run(analyze("https://github.com/..."))
```

---

**Ready to audit ML repos?** Run `repro-check audit <url>` 🚀
