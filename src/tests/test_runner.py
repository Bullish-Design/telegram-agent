#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "pytest>=7.0.0",
#     "pytest-asyncio>=0.21.0",
#     "pytest-cov>=4.0.0",
#     "pytest-mock>=3.10.0",
#     "pytest-html>=3.1.0",
#     "pytest-timeout>=2.1.0",
# ]
# ///

"""Comprehensive test runner for Telegram bot test suite."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import List

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

app = typer.Typer(help="Telegram Bot Test Runner")
console = Console()


class TestRunner:
    """Orchestrates test execution with different configurations."""

    def __init__(self):
        self.test_dir = Path(__file__).parent

    def run_unit_tests(self, verbose: bool = False) -> int:
        """Run unit tests only."""
        cmd = [
            "python",
            "-m",
            "pytest",
            "test_models.py",
            "-m",
            "not e2e and not integration",
            "--tb=short",
        ]
        if verbose:
            cmd.append("-v")

        return subprocess.run(cmd, cwd=self.test_dir).returncode

    def run_integration_tests(self, verbose: bool = False) -> int:
        """Run integration tests."""
        cmd = [
            "python",
            "-m",
            "pytest",
            "test_services.py",
            "test_integration.py",
            "-m",
            "integration or not e2e",
            "--tb=short",
        ]
        if verbose:
            cmd.append("-v")

        return subprocess.run(cmd, cwd=self.test_dir).returncode

    def run_e2e_tests(self, verbose: bool = False) -> int:
        """Run end-to-end tests."""
        cmd = ["python", "-m", "pytest", "test_e2e.py", "-m", "e2e", "--tb=long"]
        if verbose:
            cmd.append("-v")

        return subprocess.run(cmd, cwd=self.test_dir).returncode

    def run_all_tests(self, verbose: bool = False, coverage: bool = True) -> int:
        """Run complete test suite."""
        cmd = ["python", "-m", "pytest", "--tb=short"]

        if coverage:
            cmd.extend(
                [
                    "--cov=telegram_models",
                    "--cov-report=term-missing",
                    "--cov-report=html:htmlcov",
                ]
            )

        if verbose:
            cmd.append("-v")

        return subprocess.run(cmd, cwd=self.test_dir).returncode

    def run_performance_tests(self) -> int:
        """Run performance-focused tests."""
        cmd = [
            "python",
            "-m",
            "pytest",
            "-m",
            "slow or e2e",
            "--durations=0",
            "--tb=short",
        ]

        return subprocess.run(cmd, cwd=self.test_dir).returncode


@app.command()
def unit(verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")):
    """Run unit tests only."""
    console.print("[bold blue]Running Unit Tests[/bold blue]")

    runner = TestRunner()
    exit_code = runner.run_unit_tests(verbose)

    if exit_code == 0:
        console.print("[green]✅ Unit tests passed[/green]")
    else:
        console.print("[red]❌ Unit tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def integration(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
):
    """Run integration tests."""
    console.print("[bold yellow]Running Integration Tests[/bold yellow]")

    runner = TestRunner()
    exit_code = runner.run_integration_tests(verbose)

    if exit_code == 0:
        console.print("[green]✅ Integration tests passed[/green]")
    else:
        console.print("[red]❌ Integration tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def e2e(verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")):
    """Run end-to-end tests."""
    console.print("[bold magenta]Running End-to-End Tests[/bold magenta]")

    runner = TestRunner()
    exit_code = runner.run_e2e_tests(verbose)

    if exit_code == 0:
        console.print("[green]✅ E2E tests passed[/green]")
    else:
        console.print("[red]❌ E2E tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def all(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
    coverage: bool = typer.Option(
        True, "--coverage/--no-coverage", help="Generate coverage report"
    ),
    html_report: bool = typer.Option(
        True, "--html/--no-html", help="Generate HTML coverage report"
    ),
):
    """Run complete test suite."""
    console.print("[bold green]Running Complete Test Suite[/bold green]")

    runner = TestRunner()
    exit_code = runner.run_all_tests(verbose, coverage)

    if exit_code == 0:
        console.print("[green]✅ All tests passed[/green]")
        if coverage and html_report:
            console.print("📊 Coverage report: htmlcov/index.html")
    else:
        console.print("[red]❌ Some tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def performance():
    """Run performance and stress tests."""
    console.print("[bold cyan]Running Performance Tests[/bold cyan]")

    runner = TestRunner()
    exit_code = runner.run_performance_tests()

    if exit_code == 0:
        console.print("[green]✅ Performance tests passed[/green]")
    else:
        console.print("[red]❌ Performance tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def ci():
    """Run tests optimized for CI/CD."""
    console.print("[bold blue]Running CI Test Suite[/bold blue]")

    # Fast, comprehensive test run for CI
    cmd = [
        "python",
        "-m",
        "pytest",
        "--tb=short",
        "--maxfail=5",
        "--cov=telegram_models",
        "--cov-report=xml:coverage.xml",
        "--cov-fail-under=75",
        "-x",  # Stop on first failure for faster feedback
    ]

    exit_code = subprocess.run(cmd).returncode

    if exit_code == 0:
        console.print("[green]✅ CI tests passed[/green]")
    else:
        console.print("[red]❌ CI tests failed[/red]")

    raise typer.Exit(exit_code)


@app.command()
def status():
    """Show test suite status and available tests."""
    console.print("[bold]Telegram Bot Test Suite Status[/bold]")

    test_files = [
        ("test_models.py", "Pydantic model validation tests"),
        ("test_services.py", "Service layer integration tests"),
        ("test_integration.py", "Component integration tests"),
        ("test_e2e.py", "End-to-end workflow tests"),
    ]

    table = Table(title="Available Test Files")
    table.add_column("File", style="cyan")
    table.add_column("Description", style="white")
    table.add_column("Status", style="green")

    for file_name, description in test_files:
        file_path = Path(file_name)
        status = "✅ Found" if file_path.exists() else "❌ Missing"
        table.add_row(file_name, description, status)

    console.print(table)

    # Test markers summary
    markers_table = Table(title="Test Markers")
    markers_table.add_column("Marker", style="yellow")
    markers_table.add_column("Usage", style="white")

    markers = [
        ("unit", "pytest -m unit"),
        ("integration", "pytest -m integration"),
        ("e2e", "pytest -m e2e"),
        ("slow", "pytest -m 'not slow'"),
        ("webhook", "pytest -m webhook"),
        ("llm", "pytest -m llm"),
    ]

    for marker, usage in markers:
        markers_table.add_row(marker, usage)

    console.print(markers_table)


@app.command()
def setup():
    """Setup test environment and dependencies."""
    console.print("[bold]Setting up test environment[/bold]")

    # Check Python version
    if sys.version_info < (3, 11):
        console.print("[red]❌ Python 3.11+ required[/red]")
        raise typer.Exit(1)

    # Install test dependencies
    deps = [
        "pytest>=7.0.0",
        "pytest-asyncio>=0.21.0",
        "pytest-cov>=4.0.0",
        "pytest-mock>=3.10.0",
        "pytest-html>=3.1.0",
        "pytest-timeout>=2.1.0",
    ]

    console.print("Installing test dependencies...")
    for dep in deps:
        console.print(f"  • {dep}")

    cmd = ["uv", "add", "--dev"] + deps
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        console.print("[green]✅ Test environment setup complete[/green]")
    else:
        console.print(f"[red]❌ Setup failed: {result.stderr}[/red]")
        raise typer.Exit(1)


@app.command()
def lint():
    """Run code quality checks."""
    console.print("[bold]Running Code Quality Checks[/bold]")

    checks = [
        (["python", "-m", "ruff", "check", "."], "Ruff linting"),
        (["python", "-m", "mypy", "telegram_models.py"], "Type checking"),
        (["python", "-m", "black", "--check", "."], "Code formatting"),
    ]

    failed = []

    for cmd, description in checks:
        console.print(f"Running {description}...")
        result = subprocess.run(cmd, capture_output=True)

        if result.returncode == 0:
            console.print(f"[green]✅ {description} passed[/green]")
        else:
            console.print(f"[red]❌ {description} failed[/red]")
            failed.append(description)

    if failed:
        console.print(f"[red]Failed checks: {', '.join(failed)}[/red]")
        raise typer.Exit(1)
    else:
        console.print("[green]✅ All quality checks passed[/green]")


if __name__ == "__main__":
    app()
