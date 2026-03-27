"""Docker sandbox management and execution."""

import asyncio
import json
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import docker
from docker.errors import DockerException
from rich.progress import Progress, SpinnerColumn, TextColumn

logger = logging.getLogger(__name__)


class DockerSandbox:
    """
    Manages an isolated Docker container for testing repo reproducibility.
    
    Lifecycle:
    1. create() — build a Docker image from a template + repo deps
    2. run_command() — execute a command inside the container
    3. get_logs() — retrieve stdout/stderr
    4. cleanup() — destroy container and image
    """

    def __init__(
        self,
        repo_path: str,
        base_image: str = "python:3.10-slim",
        name: str = "repro-check-sandbox",
        memory_limit: str = "4g",
        cpu_count: int = 2,
        timeout: int = 600,
        network_mode: str = "bridge",
    ):
        """
        Initialize sandbox configuration.
        
        Args:
            repo_path: Path to repository to test
            base_image: Docker base image to use
            name: Name for container
            memory_limit: Memory limit (e.g., "4g")
            cpu_count: CPU cores to allocate
            timeout: Default timeout per command in seconds
            network_mode: Docker network mode (bridge, none, etc)
        """
        self.repo_path = Path(repo_path)
        self.base_image = base_image
        self.name = name
        self.memory_limit = memory_limit
        self.cpu_count = cpu_count
        self.timeout = timeout
        self.network_mode = network_mode

        self.container_id: Optional[str] = None
        self.image_id: Optional[str] = None
        self.client: Optional[docker.DockerClient] = None

    async def create(self, dockerfile_content: str = None) -> str:
        """
        Build the sandbox image and create a container.
        
        Args:
            dockerfile_content: Custom Dockerfile content (if None, uses self.base_image)
        
        Returns:
            Container ID
        """
        try:
            self.client = docker.from_env()
        except DockerException as e:
            raise Exception(f"Failed to connect to Docker daemon: {str(e)}")

        # Create build context  
        build_context_dir = Path(tempfile.mkdtemp(prefix="repro-build-"))
        dockerfile_path = build_context_dir / "Dockerfile"

        try:
            if dockerfile_content:
                dockerfile_path.write_text(dockerfile_content)
            else:
                # Create simple Dockerfile from base image
                dockerfile_path.write_text(f"""FROM {self.base_image}
WORKDIR /workspace
COPY . /workspace/
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
RUN pip install --upgrade pip setuptools wheel
""")

            # Copy repo into build context
            workspace_dir = build_context_dir / "workspace"
            if workspace_dir.exists():
                shutil.rmtree(workspace_dir)
            shutil.copytree(self.repo_path, workspace_dir)

            # Build image
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                transient=True,
            ) as progress:
                task = progress.add_task("Building Docker image...", total=None)

                try:
                    image, build_logs = self.client.images.build(
                        path=str(build_context_dir),
                        tag=self.name,
                        rm=True,
                        quiet=False,
                    )
                    self.image_id = image.id
                except Exception as e:
                    logger.error(f"Docker build failed: {e}")
                    # Try to get partial error messages
                    if hasattr(e, 'response'):
                        error_msg = e.response.get('error', str(e))
                    else:
                        error_msg = str(e)
                    raise Exception(f"Failed to build Docker image: {error_msg}")

            # Create container
            try:
                container = self.client.containers.create(
                    self.image_id,
                    name=self.name,
                    detach=True,
                    stdin_open=True,
                    tty=True,
                    working_dir="/workspace",
                    hostname="repro-check",
                    mem_limit=self.memory_limit,
                    memswap_limit=self.memory_limit,
                    network_mode=self.network_mode,
                    environment={
                        "PYTHONUNBUFFERED": "1",
                        "PYTHONDONTWRITEBYTECODE": "1",
                    },
                )
                self.container_id = container.id
                container.start()

            except Exception as e:
                logger.error(f"Failed to create container: {e}")
                raise Exception(f"Failed to create Docker container: {str(e)}")

        finally:
            # Clean up build context
            if build_context_dir.exists():
                shutil.rmtree(build_context_dir)

        return self.container_id

    async def run_command(
        self,
        command: str,
        timeout: int = None,
        workdir: str = "/workspace",
    ) -> dict:
        """
        Execute a command in the container.
        
        Args:
            command: Command to execute
            timeout: Timeout in seconds (if None, uses default)
            workdir: Working directory
        
        Returns:
            {exit_code, stdout, stderr, duration_seconds, timed_out}
        """
        if not self.container_id:
            raise Exception("Container not created yet. Call create() first.")

        if timeout is None:
            timeout = self.timeout

        import time

        start_time = time.time()
        timed_out = False

        try:
            container = self.client.containers.get(self.container_id)

            exec_result = container.exec_run(
                cmd=command,
                workdir=workdir,
                stdout=True,
                stderr=True,
                stdin=False,
                timeout=timeout,
            )

            exit_code = exec_result.exit_code
            stdout = exec_result.output.decode("utf-8", errors="ignore")
            stderr = ""  # Docker combines stdout/stderr in this implementation

        except asyncio.TimeoutError:
            timed_out = True
            exit_code = 124  # Standard timeout exit code
            stdout = ""
            stderr = "Command execution timed out"
        except docker.errors.APIError as e:
            exit_code = 1
            stdout = ""
            stderr = f"Docker API error: {str(e)}"
        except Exception as e:
            exit_code = 1
            stdout = ""
            stderr = f"Execution error: {str(e)}"

        duration = time.time() - start_time

        return {
            "exit_code": exit_code,
            "stdout": stdout,
            "stderr": stderr,
            "duration_seconds": round(duration, 2),
            "timed_out": timed_out,
        }

    async def copy_file_in(self, local_path: str, container_path: str):
        """Copy a file into the container."""
        if not self.container_id:
            raise Exception("Container not created yet.")

        container = self.client.containers.get(self.container_id)
        local_path = Path(local_path)

        if not local_path.exists():
            raise FileNotFoundError(f"Local file not found: {local_path}")

        import tarfile
        import io

        # Create tar archive of file
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w") as tar:
            tar.add(local_path, arcname=local_path.name)
        tar_buffer.seek(0)

        container.put_archive(container_path, tar_buffer)

    async def copy_file_out(self, container_path: str, local_path: str):
        """Copy a file out of the container."""
        if not self.container_id:
            raise Exception("Container not created yet.")

        container = self.client.containers.get(self.container_id)
        local_path = Path(local_path)

        try:
            stream, stat = container.get_archive(container_path)
            archive_data = b"".join(stream)

            import tarfile
            import io

            tar = tarfile.open(fileobj=io.BytesIO(archive_data))
            tar.extractall(path=str(local_path.parent))

        except Exception as e:
            raise Exception(f"Failed to copy file from container: {str(e)}")

    async def get_installed_packages(self) -> list:
        """Run pip list and return installed packages."""
        result = await self.run_command("pip list --format json")

        if result["exit_code"] == 0:
            try:
                packages = json.loads(result["stdout"])
                return packages
            except json.JSONDecodeError:
                return []

        return []

    async def check_gpu(self) -> dict | None:
        """
        Check if nvidia-smi works and return GPU info.
        Returns None if GPU not available.
        """
        result = await self.run_command("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", timeout=10)

        if result["exit_code"] == 0:
            lines = result["stdout"].strip().split("\n")
            gpus = []
            for line in lines:
                if line:
                    parts = line.split(",")
                    gpus.append({
                        "name": parts[0].strip() if len(parts) > 0 else "Unknown",
                        "memory_mb": parts[1].strip() if len(parts) > 1 else "Unknown",
                    })
            return {"available": True, "gpus": gpus}

        return {"available": False, "gpus": []}

    async def cleanup(self):
        """Remove container and image."""
        if not self.client:
            return

        try:
            if self.container_id:
                container = self.client.containers.get(self.container_id)
                container.stop(timeout=5)
                container.remove()
                logger.info(f"Removed container {self.container_id}")
        except Exception as e:
            logger.warning(f"Failed to remove container: {e}")

        try:
            if self.image_id:
                self.client.images.remove(self.image_id, force=True)
                logger.info(f"Removed image {self.image_id}")
        except Exception as e:
            logger.warning(f"Failed to remove image: {e}")

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.cleanup()
