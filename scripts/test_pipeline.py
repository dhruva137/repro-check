"""Test script for Prompt 1 - Repository Analysis Tools."""

import asyncio
import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from repro_check.tools.dep_analyzer import analyze_dependencies
from repro_check.tools.env_detector import detect_environment_needs
from repro_check.tools.readme_parser import parse_readme
from repro_check.tools.repo_cloner import clone_repo
from repro_check.tools.repo_scanner import scan_repo

console = Console()


async def test_pipeline():
    """Test the full analysis pipeline."""
    
    # Test with nanoGPT
    repo_url = "https://github.com/karpathy/nanoGPT"
    
    console.print("\n")
    console.print(Panel(
        "[bold cyan]repro-check - Analysis Pipeline Test[/bold cyan]\n"
        f"Testing with: {repo_url}",
        title="🚀 Starting",
        expand=False
    ))

    try:
        # Step 1: Clone repo
        console.print("\n[bold]Step 1: Cloning Repository[/bold]")
        with console.status("[cyan]Cloning..."):
            clone_result = await clone_repo(repo_url, depth=1)
        
        console.print(f"✅ Clone successful")
        console.print(f"   Path: {clone_result['path']}")
        console.print(f"   Commit: {clone_result['commit_hash']}")
        console.print(f"   Size: {clone_result['size_mb']}MB")
        console.print(f"   Files: {clone_result['file_count']}")
        console.print(f"   Time: {clone_result['clone_time_seconds']}s")

        # Step 2: Scan repo
        console.print("\n[bold]Step 2: Scanning Repository Structure[/bold]")
        with console.status("[cyan]Scanning..."):
            repo_scan = scan_repo(clone_result['path'])
        
        console.print(f"✅ Scan successful")
        console.print(f"   Total files: {repo_scan['structure']['total_files']}")
        console.print(f"   Total size: {repo_scan['structure']['total_size_mb']}MB")
        console.print(f"   Languages: {dict(list(repo_scan['structure']['languages'].items())[:5])}")
        console.print(f"   README: {repo_scan['readme_filename']}")
        
        if repo_scan['red_flags']:
            console.print(f"   Red flags: {len(repo_scan['red_flags'])}")
            for flag in repo_scan['red_flags'][:3]:
                console.print(f"     - {flag}")

        # Step 3: Parse README
        console.print("\n[bold]Step 3: Parsing README[/bold]")
        with console.status("[cyan]Parsing with Claude..."):
            readme_file = Path(clone_result['path']) / repo_scan['readme_filename']
            if readme_file.exists():
                readme_parsed = await parse_readme(str(readme_file))
            else:
                console.print("[yellow]⚠️  README not found, skipping parse[/yellow]")
                readme_parsed = {
                    "project_description": "Unable to parse",
                    "install_steps": [],
                    "run_commands": [],
                    "python_version": None,
                    "cuda_required": False,
                    "quality_score": 0
                }
        
        console.print(f"✅ Parse successful")
        console.print(f"   Description: {readme_parsed.get('project_description', 'N/A')[:50]}...")
        console.print(f"   Install steps: {len(readme_parsed.get('install_steps', []))}")
        console.print(f"   Run commands: {len(readme_parsed.get('run_commands', []))}")
        console.print(f"   Python version: {readme_parsed.get('python_version', 'Not specified')}")
        console.print(f"   CUDA required: {readme_parsed.get('cuda_required', False)}")
        console.print(f"   Quality score: {readme_parsed.get('quality_score', 0)}/10")

        # Step 4: Analyze dependencies
        console.print("\n[bold]Step 4: Analyzing Dependencies[/bold]")
        with console.status("[cyan]Analyzing..."):
            dep_analysis = analyze_dependencies(clone_result['path'])
        
        console.print(f"✅ Analysis successful")
        console.print(f"   Dependency files: {dep_analysis['dep_files_found']}")
        console.print(f"   Total dependencies: {dep_analysis['total_deps']}")
        console.print(f"   Pinned: {dep_analysis['pinned_deps']} / Unpinned: {dep_analysis['unpinned_deps']}")
        console.print(f"   CUDA deps: {len(dep_analysis['cuda_deps'])}")
        console.print(f"   Risk level: {dep_analysis['risk_assessment']}")
        
        if dep_analysis['risk_reasons']:
            for reason in dep_analysis['risk_reasons'][:3]:
                console.print(f"     - {reason}")

        # Step 5: Detect environment
        console.print("\n[bold]Step 5: Detecting Environment Requirements[/bold]")
        with console.status("[cyan]Detecting..."):
            env_detection = detect_environment_needs(repo_scan, dep_analysis, readme_parsed)
        
        console.print(f"✅ Detection successful")
        console.print(f"   Python version: {env_detection['python_version']}")
        console.print(f"   Package manager: {env_detection['package_manager']}")
        console.print(f"   Needs GPU: {env_detection['needs_gpu']}")
        console.print(f"   Base image: {env_detection['base_docker_image']}")
        console.print(f"   Est. RAM: {env_detection['estimated_ram_gb']}GB")
        console.print(f"   Est. Disk: {env_detection['estimated_disk_gb']}GB")
        console.print(f"   System packages: {', '.join(env_detection['system_packages'][:3])}...")

        # Summary table
        console.print("\n[bold]Summary Table[/bold]")
        table = Table(title="Analysis Results")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="magenta")
        
        table.add_row("Repository", repo_url.split('/')[-1])
        table.add_row("Total Files", str(repo_scan['structure']['total_files']))
        table.add_row("Total Dependencies", str(dep_analysis['total_deps']))
        table.add_row("Risk Level", dep_analysis['risk_assessment'])
        table.add_row("GPU Required", str(env_detection['needs_gpu']))
        table.add_row("README Quality", str(readme_parsed.get('quality_score', 0)) + "/10")
        
        console.print(table)

        console.print("")
        console.print(Panel(
            "[bold green]✅ Full pipeline completed successfully![/bold green]",
            title="Success",
            expand=False
        ))

        return True

    except Exception as e:
        console.print(f"\n[bold red]❌ Error: {str(e)}[/bold red]")
        import traceback
        console.print("[dim]" + traceback.format_exc() + "[/dim]")
        return False


if __name__ == "__main__":
    success = asyncio.run(test_pipeline())
    exit(0 if success else 1)
