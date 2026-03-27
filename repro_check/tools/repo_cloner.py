"""Repository cloning and git operations."""

import asyncio
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import git
from rich.progress import Progress, SpinnerColumn, TextColumn

from repro_check.config import settings


async def clone_repo(
    url: str,
    target_dir: Optional[str] = None,
    branch: Optional[str] = None,
    commit: Optional[str] = None,
    depth: int = 1,
) -> dict:
    """
    Clone a GitHub repo with optional branch/commit checkout.
    
    Args:
        url: Git repository URL (https, git@, etc)
        target_dir: Target directory. If None, uses temp directory.
        branch: Optional branch to checkout
        commit: Optional commit hash to checkout
        depth: Clone depth (default 1 for shallow clone)
    
    Returns:
        {
            path,
            commit_hash,
            branch,
            size_mb,
            file_count,
            clone_time_seconds
        }
    """
    import time

    start_time = time.time()

    # Normalize URL
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]

    # Determine repo name
    repo_name = url.split("/")[-1]

    # Create target directory
    if target_dir is None:
        target_dir = str(Path(settings.temp_dir) / repo_name)

    Path(target_dir).parent.mkdir(parents=True, exist_ok=True)

    # Clean up if exists (with retry for Windows)
    if Path(target_dir).exists():
        try:
            shutil.rmtree(target_dir)
        except PermissionError:
            # On Windows, sometimes .git files are locked. Retry with ignore_errors
            import time
            time.sleep(0.5)
            shutil.rmtree(target_dir, ignore_errors=True)

    # Use rich progress for feedback during async operation
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task(f"Cloning {repo_name}...", total=None)

        try:
            # Run git clone in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            repo = await loop.run_in_executor(
                None,
                _do_clone,
                url,
                target_dir,
                branch,
                commit,
                depth,
            )
        except git.GitCommandError as e:
            raise Exception(f"Failed to clone {url}: {str(e)}")
        except Exception as e:
            raise Exception(f"Unexpected error cloning {url}: {str(e)}")

    # Get commit info
    try:
        commit_hash = repo.head.commit.hexsha[:7]
        current_branch = repo.active_branch.name if repo.active_branch else "detached"
    except Exception:
        commit_hash = "unknown"
        current_branch = "unknown"

    # Calculate size
    total_size = sum(f.stat().st_size for f in Path(target_dir).rglob("*") if f.is_file())
    size_mb = total_size / (1024 * 1024)

    # File count
    file_count = sum(1 for _ in Path(target_dir).rglob("*") if _.is_file())

    finished_time = time.time() - start_time

    return {
        "path": target_dir,
        "commit_hash": commit_hash,
        "branch": current_branch,
        "size_mb": round(size_mb, 2),
        "file_count": file_count,
        "clone_time_seconds": round(finished_time, 2),
    }


def _do_clone(
    url: str, target_dir: str, branch: Optional[str], commit: Optional[str], depth: int
) -> git.Repo:
    """Actual clone operation (runs in thread pool)."""
    # Clone
    repo = git.Repo.clone_from(url, target_dir, depth=depth, branch=branch)

    # Checkout specific commit if requested
    if commit:
        repo.heads.master.checkout(commit)

    # Update submodules
    try:
        repo.git.submodule("update", "--init", "--recursive")
    except git.GitCommandError:
        # Submodules may not exist, that's okay
        pass

    return repo
