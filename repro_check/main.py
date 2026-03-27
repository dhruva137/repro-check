"""Main CLI entry point for repro-check."""

import asyncio
import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table

from repro_check.agent.orchestrator import ReproCheckAgent
from repro_check.config import settings
from repro_check.tools.report_writer import generate_markdown_report, save_report

app = typer.Typer(help="Automated Reproducibility Checker for ML Paper Repositories")
console = Console()


@app.command()
def audit(
    repo_url: str = typer.Argument(..., help="GitHub repository URL to audit"),
    paper: Optional[str] = typer.Option(None, "--paper", help="Associated paper title or ArXiv ID"),
    branch: Optional[str] = typer.Option(None, "--branch", help="Specific branch to check"),
    commit: Optional[str] = typer.Option(None, "--commit", help="Specific commit to check"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Save report to file"),
    format: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown, json, html"),
    cpu_only: bool = typer.Option(True, "--cpu-only/--with-gpu", help="Test CPU-only mode"),
    timeout: int = typer.Option(600, "--timeout", help="Timeout per command in seconds"),
    auto_fix: bool = typer.Option(True, "--auto-fix/--no-auto-fix", help="Attempt to auto-fix issues"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
    no_docker: bool = typer.Option(False, "--no-docker", help="Analysis only, skip Docker tests"),
):
    """
    Run reproducibility audit on a GitHub repository.
    
    This tool clones a repository, analyzes its structure, tests if it builds
    and runs, and generates a reproducibility report with a letter grade.
    
    Example:
        repro-check audit https://github.com/karpathy/nanoGPT --output report.md
    """
    # Show welcome
    console.print("\n")
    console.print(Panel(
        "[bold cyan]repro-check[/bold cyan] — Automated Reproducibility Audit\n"
        f"Repository: {repo_url}",
        title="🚀 Starting Audit",
        expand=False,
        style="blue"
    ))

    # Run audit
    try:
        agent = ReproCheckAgent()
        
        with console.status("[cyan]Running audit (this may take several minutes)..."):
            report = asyncio.run(agent.run_audit(repo_url))

        # Display results
        if format == "markdown":
            _display_markdown_report(report)
        elif format == "json":
            _display_json_report(report)

        # Save if requested
        if output:
            if format == "markdown":
                save_report(report, output)
            else:
                Path(output).write_text(json.dumps(report.model_dump(), indent=2))
            console.print(f"\n✅ Report saved to {output}")

    except Exception as e:
        console.print(f"[bold red]❌ Audit failed: {e}[/bold red]")
        console.print("[dim]Enable --verbose for more details[/dim]")
        raise typer.Exit(1)


@app.command()
def scan(
    repo_url: str = typer.Argument(..., help="GitHub repository URL to scan"),
    branch: Optional[str] = typer.Option(None, "--branch", help="Specific branch"),
):
    """
    Quick scan without Docker testing.
    
    Analyzes repository structure and dependencies without attempting to build/run.
    Fast mode for quick insights.
    """
    console.print("\n[cyan]Quick repository scan (no Docker)[/cyan]\n")

    try:
        from repro_check.tools.repo_cloner import clone_repo
        from repro_check.tools.repo_scanner import scan_repo

        with console.status("[cyan]Cloning repository..."):
            clone_result = asyncio.run(clone_repo(repo_url, branch=branch, depth=1))

        with console.status("[cyan]Scanning structure..."):
            scan_result = scan_repo(clone_result["path"])

        # Display structure
        console.print(Panel(
            f"[bold]{scan_result['name']}[/bold]\n"
            f"Files: {scan_result['structure']['total_files']} | "
            f"Size: {scan_result['structure']['total_size_mb']}MB",
            title="📊 Repository Info"
        ))

        # Languages
        langs_table = Table(title="Languages Found")
        langs_table.add_column("Language", style="cyan")
        langs_table.add_column("Files", style="magenta")
        for ext, count in list(scan_result['structure']['languages'].items())[:10]:
            langs_table.add_row(ext, str(count))
        console.print(langs_table)

        # Red flags
        if scan_result['red_flags']:
            flags_table = Table(title="⚠️  Red Flags")
            flags_table.add_column("Flag", style="red")
            for flag in scan_result['red_flags']:
                flags_table.add_row(flag)
            console.print(flags_table)

    except Exception as e:
        console.print(f"[bold red]❌ Scan failed: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def dockerfile(
    repo_url: str = typer.Argument(..., help="GitHub repository URL"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Save Dockerfile to file"),
):
    """
    Generate a working Dockerfile for a repository.
    
    Analyzes the repository and generates an optimized Dockerfile
    that should successfully build the project.
    """
    console.print("\n[cyan]Generating Dockerfile[/cyan]\n")

    try:
        from repro_check.tools.dockerfile_generator import generate_dockerfile
        from repro_check.tools.repo_cloner import clone_repo
        from repro_check.tools.repo_scanner import scan_repo
        from repro_check.tools.dep_analyzer import analyze_dependencies
        from repro_check.tools.env_detector import detect_environment_needs
        from repro_check.tools.readme_parser import parse_readme

        with console.status("[cyan]Analyzing repository..."):
            clone_result = asyncio.run(clone_repo(repo_url, depth=1))
            repo_scan = scan_repo(clone_result["path"])
            dep_analysis = analyze_dependencies(clone_result["path"])
            env_detection = detect_environment_needs(
                repo_scan, dep_analysis, {}
            )

            # Parse readme if exists
            if repo_scan['readme_filename']:
                readme_path = Path(clone_result['path']) / repo_scan['readme_filename']
                readme_parsed = asyncio.run(parse_readme(str(readme_path)))
            else:
                readme_parsed = {}

            dockerfile_content = asyncio.run(generate_dockerfile(
                repo_scan, dep_analysis, env_detection, readme_parsed, {}
            ))

        # Display Dockerfile
        syntax = Syntax(dockerfile_content, "dockerfile", theme="monokai", line_numbers=True)
        console.print(Panel(syntax, title="🐳 Generated Dockerfile"))

        # Save if requested
        if output:
            Path(output).write_text(dockerfile_content)
            console.print(f"\n✅ Dockerfile saved to {output}")

    except Exception as e:
        console.print(f"[bold red]❌ Generation failed: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def badge(
    repo_url: str = typer.Argument(..., help="GitHub repository URL"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Save badge to file"),
):
    """
    Generate a reproducibility badge for embedding in README.
    
    Creates an SVG badge showing the reproducibility score that can be
    embedded in GitHub READMEs.
    """
    console.print("\n[cyan]Generating reproducibility badge[/cyan]\n")

    try:
        agent = ReproCheckAgent()
        
        with console.status("[cyan]Running audit..."):
            report = asyncio.run(agent.run_audit(repo_url))

        badge_svg = _generate_badge_svg(report.score)

        console.print("[green]Badge generated![/green]")
        console.print("\nEmbed in README:")
        console.print(f"![repro-check]({output or 'badge.svg'})")

        if output:
            Path(output).write_text(badge_svg)
            console.print(f"✅ Badge saved to {output}")
        else:
            console.print(badge_svg)

    except Exception as e:
        console.print(f"[bold red]❌ Badge generation failed: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def version():
    """Show version information."""
    from repro_check import __version__
    console.print(f"repro-check v{__version__}")


def _display_markdown_report(report):
    """Display markdown report in console."""
    markdown = generate_markdown_report(report)
    
    # Show key metrics
    metrics_table = Table(title="📊 Key Metrics")
    metrics_table.add_column("Metric", style="cyan")
    metrics_table.add_column("Value", style="green")
    
    metrics_table.add_row("Score", f"[bold]{report.score}[/bold]")
    metrics_table.add_row("Install", "✅" if report.install_result.passed else "❌")
    metrics_table.add_row("Import", "✅" if report.import_result.passed else "❌")
    metrics_table.add_row("Run", "✅" if report.run_result.passed else "❌")
    metrics_table.add_row("Audit Time", f"{report.total_audit_time_seconds:.1f}s")
    
    console.print("\n")
    console.print(metrics_table)
    
    # Show issues
    if report.issues:
        issues_table = Table(title="⚠️  Issues Found")
        issues_table.add_column("Type", style="yellow")
        issues_table.add_column("Description")
        for issue in report.issues[:5]:
            issues_table.add_row(issue.get('type', 'N/A'), issue.get('description', 'N/A'))
        console.print(issues_table)


def _display_json_report(report):
    """Display JSON report."""
    console.print(json.dumps(report.model_dump(), indent=2))


def _generate_badge_svg(score: str) -> str:
    """Generate an SVG badge."""
    colors = {
        "A": "28a745",  # green
        "B": "ffc107",  # yellow
        "C": "fd7e14",  # orange
        "D": "dc3545",  # red
        "F": "6c757d",  # gray
    }

    color = colors.get(score, "999999")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="160" height="20" role="img" aria-label="reproducibility: {score}"><title>reproducibility: {score}</title><linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb"/><stop offset="1" stop-color="#111"/></linearGradient><clipPath id="r"><rect width="160" height="20" rx="3" fill="#fff"/></clipPath><g clip-path="url(#r)"><rect width="119" height="20" fill="#555"/><rect x="119" width="41" height="20" fill="#{color}"/><rect width="160" height="20" fill="url(#s)"/></g><g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" text-rendering="geometricPrecision" font-size="110"><text aria-hidden="true" x="605" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="1090">reproducibility</text><text x="605" y="140" transform="scale(.1)" fill="#fff" textLength="1090">reproducibility</text><text aria-hidden="true" x="1385" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="310">{score}</text><text x="1385" y="140" transform="scale(.1)" fill="#fff" textLength="310">{score}</text></g></svg>"""


@app.command()
def web(
    port: int = typer.Option(8000, "--port", "-p", help="Port to run web server on"),
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host to bind to"),
):
    """
    Launch interactive web UI for repro-check.
    
    The web UI provides:
    - Real-time audit execution
    - Model switching (select from installed Ollama models)
    - Beautiful results dashboard
    - Support for multiple LLMs
    
    Example:
        repro-check web
        # Open browser to http://localhost:8000
    """
    console.print("\n")
    console.print(Panel(
        "[bold cyan]🌐 repro-check Web UI[/bold cyan]\n"
        f"Starting server on http://{host}:{port}",
        title="Web Server"
    ))
    
    try:
        import uvicorn
        from repro_check.web.api import app as fastapi_app
        
        console.print("[bold green]✓ Opening browser...[/bold green]")
        console.print(f"\n[cyan]Visit:[/cyan] http://{host}:{port}")
        console.print("[yellow]Press Ctrl+C to stop[/yellow]\n")
        
        # Optional: try to open browser
        try:
            import webbrowser
            webbrowser.open(f"http://{host}:{port}")
        except:
            pass
        
        uvicorn.run(
            fastapi_app,
            host=host,
            port=port,
            log_level="info"
        )
    except Exception as e:
        console.print(f"[bold red]❌ Failed to start web server: {e}[/bold red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
