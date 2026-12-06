import os
import sys
import asyncio
import subprocess
from pathlib import Path
from typing import Optional, List
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from app.config import settings
from app.database import init_raw_sqlite, get_raw_connection
from app.routine_worker import RoutineRequest, RoutineTask, run_routine_task

app = typer.Typer(
    name="agy",
    help="AIOS (Agent Operating System) Unified CLI",
    add_completion=False,
)
console = Console()


@app.callback()
def main_callback(ctx: typer.Context):
    """Initializes the database on CLI invocation."""
    if ctx.invoked_subcommand != "cheap":
        init_raw_sqlite()


@app.command("cheap")
def cheap_cmd(
    task: RoutineTask = typer.Argument(..., help="Allowlisted routine task"),
    text: Optional[str] = typer.Option(None, "--text", "-t", help="Source text; defaults to stdin"),
    instruction: str = typer.Option("", "--instruction", "-i", help="Task-specific constraint"),
    json_output: bool = typer.Option(False, "--json", help="Require JSON and print the full result envelope"),
    max_tokens: int = typer.Option(800, "--max-tokens", min=1, max=2048),
    source: str = typer.Option("shell", "--source", help="Calling CLI or project identifier"),
    project_id: str = typer.Option("unknown", "--project", help="Project identifier for usage accounting"),
):
    """Delegates a bounded, read-only text transformation to DeepSeek Chat."""
    source_text = text if text is not None else sys.stdin.read()
    if not source_text.strip():
        raise typer.BadParameter("Provide source text with --text or stdin")

    request = RoutineRequest(
        task=task,
        text=source_text,
        instruction=instruction,
        json_output=json_output,
        max_tokens=max_tokens,
        source=source,
        project_id=project_id,
    )
    result = asyncio.run(run_routine_task(request))
    typer.echo(result.model_dump_json() if json_output else result.content)


@app.command("status")
def status_cmd():
    """Displays real-time system status, mode, and token metrics."""
    from app.models.router import TokenLedgerService

    console.print(Panel.fit(
        f"[bold cyan]AIOS (Agent Operating System) System Status[/bold cyan]\n"
        f"Mode: [bold {'green' if settings.AIOS_MODE == 'RUNNING' else 'yellow'}]{settings.AIOS_MODE}[/]\n"
        f"Fast Model: [magenta]{settings.MODEL_DEEPSEEK_FLASH}[/]\n"
        f"Architect Model: [magenta]{settings.MODEL_GEMINI_ARCHITECT}[/]\n"
        f"Grok Model: [magenta]{settings.MODEL_GROK}[/] "
        f"({'configured' if settings.XAI_API_KEY.strip() else 'not configured'})\n"
        f"Auth Enabled: [yellow]{settings.ENABLE_AUTH}[/]",
        title="🤖 AIOS Core",
        border_style="cyan"
    ))

    # Monthly Metrics
    metrics = TokenLedgerService.get_monthly_metrics()
    table = Table(title="📊 Current Month Telemetry", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="dim")
    table.add_column("Value", justify="right")

    total_runs = sum(metrics.runs_count_by_tier.values())
    table.add_row("Total Executions", str(total_runs))
    table.add_row("Prompt Tokens", f"{metrics.total_prompt_tokens:,}")
    table.add_row("Completion Tokens", f"{metrics.total_completion_tokens:,}")
    table.add_row("Cached Tokens", f"{metrics.total_cached_prompt_tokens:,}")
    table.add_row("Total Cost (USD)", f"${metrics.total_cost_usd:.4f}")
    table.add_row("Budget Used", f"{metrics.budget_used_percent:.1f}% of €{metrics.budget_eur_limit:.2f}")

    console.print(table)


@app.command("init")
def init_project(
    name: str = typer.Argument(..., help="Unique name/ID of the new project"),
    path: Optional[str] = typer.Option(None, "--path", "-p", help="Target filesystem path"),
    purpose: Optional[str] = typer.Option(None, "--purpose", help="Primary objective of the project"),
):
    """Scaffolds a new AIOS-standardized project structure."""
    target_dir = Path(path or name).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    # Scaffolding directories
    (target_dir / ".aios").mkdir(exist_ok=True)
    (target_dir / "src").mkdir(exist_ok=True)
    (target_dir / "tests").mkdir(exist_ok=True)

    # Scaffold starter files
    (target_dir / "src" / "__init__.py").write_text("")
    (target_dir / "tests" / "__init__.py").write_text("")
    (target_dir / "tests" / "test_starter.py").write_text(
        "def test_environment():\n    assert True\n"
    )
    (target_dir / "AIOS_RULES.md").write_text(
        f"# Project Rules: {name}\n\n"
        "1. Open-Source First (Rule #1): Search for established OSS before custom building.\n"
        "2. AST Cleanliness: Every file must pass syntax compilation before commit.\n"
    )
    (target_dir / "README.md").write_text(
        f"# {name}\n\n{purpose or 'Project managed under AIOS.'}\n"
    )

    # Initialize Git if not present
    if not (target_dir / ".git").exists():
        try:
            subprocess.run(["git", "init", "-b", "main"], cwd=target_dir, check=True, capture_output=True)
        except Exception:
            pass

    # Register in AIOS DB
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO projects (id, name, path, purpose, status)
        VALUES (?, ?, ?, ?, 'ACTIVE');
    """, (name.lower().replace(" ", "-"), name, str(target_dir), purpose or "AIOS Managed Project"))
    conn.commit()
    conn.close()

    console.print(Panel(
        f"[bold green]✓ Successfully scaffolded project:[/bold green] [bold cyan]{name}[/bold cyan]\n"
        f"Path: [dim]{target_dir}[/dim]\n"
        f"Scaffolded: [yellow].aios/, src/, tests/, AIOS_RULES.md, README.md[/yellow]",
        title="🚀 Project Initialized",
        border_style="green"
    ))


@app.command("run")
def run_task(
    task_id: str = typer.Argument(..., help="Task or Ticket ID (e.g. AIOS-T10)"),
    title: str = typer.Argument(..., help="Task objective / title"),
    desc: Optional[str] = typer.Option(None, "--desc", "-d", help="Detailed specification"),
    repo: Optional[str] = typer.Option(None, "--repo", "-r", help="Target git repository path (defaults to current dir)"),
    verify_cmd: Optional[str] = typer.Option(None, "--verify", "-v", help="Custom verification command"),
):
    """Executes an autonomous 2-agent development cycle (Gemini Architect + DeepSeek Dev)."""
    from app.services.workflow_engine import CoreWorkflowEngine

    repo_path = str(Path(repo or ".").resolve())
    description = desc or title

    console.print(f"[bold cyan]Starting AIOS 2-Agent Core Statechart for [bold yellow]{task_id}[/bold yellow]...[/bold cyan]")
    
    engine = CoreWorkflowEngine(max_correction_cycles=2)
    result = asyncio.run(engine.execute_task(
        task_id=task_id,
        task_title=title,
        task_description=description,
        repo_path=repo_path,
        custom_verify_cmd=verify_cmd,
    ))

    if result.success:
        console.print(Panel(
            f"[bold green]✓ Task Completed Successfully![/bold green]\n\n"
            f"Branch: [bold magenta]{result.branch_name}[/bold magenta]\n"
            f"Modified Files: [yellow]{', '.join(result.files_modified)}[/yellow]\n"
            f"Correction Cycles: [cyan]{result.correction_cycles}[/cyan]\n"
            f"Status: [bold green]{result.state}[/bold green]",
            title=f"🎉 Workflow Success — {task_id}",
            border_style="green"
        ))
    else:
        console.print(Panel(
            f"[bold red]✗ Task Execution Failed[/bold red]\n\n"
            f"State: [bold red]{result.state}[/bold red]\n"
            f"Error: [yellow]{result.error_message}[/yellow]\n"
            f"Correction Cycles Made: [cyan]{result.correction_cycles}[/cyan]",
            title=f"⚠️ Workflow Failure — {task_id}",
            border_style="red"
        ))
        raise typer.Exit(code=1)


@app.command("audit")
def audit_cmd(
    days: int = typer.Option(7, "--days", "-d", help="Analysis time window in days"),
    log_to_file: bool = typer.Option(True, "--log/--no-log", help="Append audit to AIOS_EVOLUTION_LOG.md"),
):
    """Runs continuous evolution audit and reports health score & anti-slop findings."""
    from app.services.evolution_engine import EvolutionEngine

    console.print(f"[bold cyan]Running AIOS Evolution Engine Audit (Last {days} days)...[/bold cyan]")
    
    engine = EvolutionEngine()
    report = asyncio.run(engine.generate_audit_report(days_back=days))

    # Health score display
    health_color = "green" if report.health_score >= 80 else "yellow" if report.health_score >= 60 else "red"
    console.print(Panel.fit(
        f"[bold {health_color}]Global Health Score: {report.health_score} / 100[/bold {health_color}]\n"
        f"Total Executions: {report.total_runs} | Total Cost: ${report.total_cost_usd:.4f} | Avg Latency: {report.avg_latency_ms:.1f}ms",
        title=f"📊 AIOS Evolution Audit — {report.audit_date}",
        border_style=health_color
    ))

    # Findings table
    table = Table(title="🔍 Anti-Slop & Knowledge Promotion", show_header=True, header_style="bold cyan")
    table.add_column("Category", style="magenta")
    table.add_column("Finding / Directive")

    for f in report.anti_slop_findings:
        table.add_row("Anti-Slop", f)
    for p in report.knowledge_promotion_recommendations:
        table.add_row("Promotion (C1→C3)", p)
    for a in report.actionable_improvements:
        table.add_row("Directive", a)

    console.print(table)

    if log_to_file:
        success = engine.append_audit_to_log(report)
        if success:
            console.print("[dim green]✓ Appended audit report to AIOS_EVOLUTION_LOG.md[/dim green]")


@app.command("query")
def query_cmd(
    query_text: str = typer.Argument(..., help="Search query for project rules, architecture, or lessons"),
    top_k: int = typer.Option(5, "--top", "-k", help="Number of results to return"),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filter by category (e.g. TOKEN_ECONOMY, CODE_SAFETY)"),
):
    """Performs hybrid search (Vector + BM25 FTS5) across the AIOS Knowledge Base."""
    from app.tools.knowledge_server import search_knowledge_hybrid

    results = search_knowledge_hybrid(query=query_text, top_k=top_k, category_filter=category)

    if not results:
        console.print(f"[yellow]No knowledge nodes found matching:[/yellow] '{query_text}'")
        return

    table = Table(title=f"🧠 Hybrid Knowledge Search Results ({len(results)} found)", show_header=True, header_style="bold cyan")
    table.add_column("Level", style="bold")
    table.add_column("Title", style="magenta")
    table.add_column("Category", style="dim")
    table.add_column("Summary")
    table.add_column("RRF Score", justify="right", style="green")

    for r in results:
        level_color = "red" if r["confidence_level"] == "C3_LAW" else "yellow" if r["confidence_level"] == "C2_VALIDATED" else "cyan"
        table.add_row(
            f"[{level_color}]{r['confidence_level']}[/{level_color}]",
            r["title"],
            r["category"],
            r["summary"],
            f"{r['rrf_score']:.4f}"
        )

    console.print(table)


@app.command("graph")
def graph_cmd(
    export_html: bool = typer.Option(False, "--html", help="Export interactive HTML graph topology"),
    output_file: Optional[str] = typer.Option(None, "--out", "-o", help="Target path for HTML export"),
):
    """Visualizes knowledge rule dependencies, confidence levels, and hub nodes."""
    from app.services.graph_visualizer import GraphVisualizer
    from app.services.promotion_engine import PromotionEngine

    viz = GraphVisualizer()
    engine = PromotionEngine()

    centrality = engine.calculate_centrality()
    cycles = engine.detect_cycles()

    console.print(Panel.fit(
        f"[bold cyan]Total Rules:[/bold cyan] {len(centrality)} | "
        f"[bold {'red' if cycles else 'green'}]Cycles Detected:[/bold {'red' if cycles else 'green'}] {len(cycles)}",
        title="🌐 AIOS Knowledge Dependency Graph",
        border_style="cyan"
    ))

    if centrality:
        table = Table(title="Rule Topology & Centrality", show_header=True, header_style="bold cyan")
        table.add_column("Level", style="bold")
        table.add_column("Rule Title", style="magenta")
        table.add_column("Centrality", justify="right")
        table.add_column("In / Out", justify="center")
        table.add_column("Role", style="bold")

        for nid, info in centrality.items():
            lvl = info["confidence_level"]
            lvl_color = "red" if lvl == "C3_LAW" else "yellow" if lvl == "C2_VALIDATED" else "cyan"
            role = "[bold magenta]🔥 HUB RULE[/bold magenta]" if info["is_hub_node"] else "[dim]Standard[/dim]"
            table.add_row(
                f"[{lvl_color}]{lvl}[/{lvl_color}]",
                info["title"],
                f"{info['degree_centrality']:.3f}",
                f"{info['in_degree']} / {info['out_degree']}",
                role
            )
        console.print(table)

    if export_html or output_file:
        out = viz.export_interactive_html(output_file)
        console.print(f"[bold green]✓ Interactive HTML topology exported to:[/bold green] {out}")


@app.command("promote")
def promote_cmd(
    auto_apply: bool = typer.Option(False, "--apply", "-y", help="Automatically execute eligible promotions"),
    min_c2: int = typer.Option(3, "--min-c2", help="Minimum verified occurrences for C2 promotion"),
    min_c3: int = typer.Option(10, "--min-c3", help="Minimum verified occurrences for C3 promotion"),
):
    """Evaluates rules for C1 -> C2 -> C3 autonomous promotions."""
    from app.services.promotion_engine import PromotionEngine

    engine = PromotionEngine()
    candidates = engine.evaluate_and_promote(
        auto_execute=auto_apply,
        min_c2_occurrences=min_c2,
        min_c3_occurrences=min_c3
    )

    if not candidates:
        console.print("[dim green]All rules are up-to-date with current occurrence thresholds.[/dim green]")
        return

    table = Table(title=f"📈 Rule Promotions ({len(candidates)} candidates)", show_header=True, header_style="bold cyan")
    table.add_column("Rule Title", style="magenta")
    table.add_column("Transition", style="bold")
    table.add_column("Occurrences", justify="center")
    table.add_column("Status", style="bold green" if auto_apply else "yellow")
    table.add_column("Rationale")

    for c in candidates:
        table.add_row(
            c["title"],
            f"{c['current_confidence']} ➔ {c['target_confidence']}",
            str(c["occurrences"]),
            c["status"],
            c["rationale"]
        )

    console.print(table)


@app.command("notify")
def notify_cmd(
    message: str = typer.Argument(..., help="Message text to send to founder via Telegram"),
):
    """Sends a notification alert to the founder via Telegram."""
    from app.services.telegram_bot import TelegramBotService
    bot = TelegramBotService()
    success = asyncio.run(bot.send_notification(message))
    if success:
        console.print(f"[bold green]✓ Notification sent:[/bold green] {message}")
    else:
        console.print(f"[bold red]✗ Failed to send notification[/bold red]")


@app.command("gate")
def gate_cmd(
    action: str = typer.Argument("list", help="Subcommand: list | approve <id> | reject <id>"),
    target_id: Optional[str] = typer.Argument(None, help="Action ID to approve/reject"),
):
    """Manages Human Action Gate requests (Constitution §2.2)."""
    from app.services.action_gate import ActionGateService
    from app.database import get_raw_connection

    gate_svc = ActionGateService()

    if action == "list":
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM action_requests ORDER BY created_at DESC LIMIT 20;")
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            console.print("[dim green]No action gate requests recorded.[/dim green]")
            return

        table = Table(title="🚨 Human Action Gate Requests", show_header=True, header_style="bold cyan")
        table.add_column("ID", style="bold")
        table.add_column("Type", style="magenta")
        table.add_column("Title")
        table.add_column("Status", style="bold")
        table.add_column("Requested By", style="dim")
        table.add_column("Created At", style="dim")

        for r in rows:
            status_color = "green" if r["status"] == "APPROVED" else "red" if r["status"] == "REJECTED" else "yellow"
            table.add_row(
                r["id"],
                r["action_type"],
                r["title"],
                f"[{status_color}]{r['status']}[/{status_color}]",
                r["requested_by"],
                str(r["created_at"])[:19]
            )
        console.print(table)

    elif action == "approve" and target_id:
        res = gate_svc.resolve_request(target_id, approved=True, resolved_by="CLI_FOUNDER")
        console.print(f"[bold green]✓ Action {target_id} APPROVED.[/bold green]")

    elif action == "reject" and target_id:
        res = gate_svc.resolve_request(target_id, approved=False, resolved_by="CLI_FOUNDER")
        console.print(f"[bold red]✗ Action {target_id} REJECTED.[/bold red]")

    else:
        console.print("[yellow]Usage: agy gate [list | approve <id> | reject <id>][/yellow]")


@app.command("onboard")
def onboard_cmd(
    project_path: str = typer.Argument(..., help="Path to the project directory to onboard"),
    no_rules: bool = typer.Option(False, "--no-rules", help="Skip knowledge rule extraction"),
):
    """Autonomously onboards a project directory into AIOS (profile, tech stack, knowledge rules)."""
    from app.services.onboarding_service import OnboardingService

    svc = OnboardingService()
    resolved = str(Path(project_path).expanduser().resolve())

    with console.status(f"[bold cyan]Onboarding {resolved}…[/bold cyan]"):
        try:
            result = svc.onboard_project(resolved, extract_rules=not no_rules)
        except Exception as e:
            console.print(f"[bold red]✗ Onboarding failed:[/bold red] {e}")
            raise typer.Exit(1)

    console.print(Panel.fit(
        f"[bold green]✓ Project Onboarded:[/bold green] [magenta]{result['name']}[/magenta]\n"
        f"[dim]ID:[/dim] {result['project_id']}",
        border_style="green"
    ))

    table = Table(title="Project Profile", show_header=True, header_style="bold cyan")
    table.add_column("Field", style="dim")
    table.add_column("Value")

    table.add_row("Purpose", result["purpose"][:100])
    table.add_row("Tech Stack", ", ".join(result["tech_stack"]) if result["tech_stack"] else "—")
    table.add_row("Calculated ROI", f"{result['roi']:.1f}")
    table.add_row("Blocker", result["blocker"] or "—")
    table.add_row("Next Action", result["next_action"] or "—")
    table.add_row("Rules Extracted", str(len(result["rules_extracted"])))

    console.print(table)


@app.command("sync")
def sync_cmd(
    report: bool = typer.Option(False, "--report", "-r", help="Show health diff report across all projects"),
):
    """Cross-repository sync: broadcasts C3_LAW rules and reports health divergence."""
    from app.services.onboarding_service import OnboardingService

    svc = OnboardingService()

    # 1. Cross-repo law broadcast
    with console.status("[bold cyan]Syncing C3_LAW rules across all projects…[/bold cyan]"):
        sync_result = svc.cross_repo_sync()

    console.print(Panel.fit(
        f"[bold green]✓ Cross-Repo Sync Complete[/bold green]\n"
        f"[dim]C3 Laws:[/dim] {sync_result['c3_laws_found']} | "
        f"[dim]Active Projects:[/dim] {sync_result['active_projects']} | "
        f"[dim]Broadcast Actions:[/dim] {sync_result['broadcast_actions']}",
        border_style="cyan"
    ))

    for law in sync_result["laws"]:
        console.print(f"  [red]⚖ LAW:[/red] {law['title'][:80]}")

    # 2. Optionally show health diff
    if report:
        diff = svc.health_diff_report()
        if not diff:
            console.print("[dim green]No projects in portfolio yet.[/dim green]")
            return

        table = Table(title="📊 Project Health Diff Report", show_header=True, header_style="bold cyan")
        table.add_column("Project", style="magenta")
        table.add_column("Health", justify="center")
        table.add_column("ROI", justify="center")
        table.add_column("Status")
        table.add_column("Δ Avg", justify="center")
        table.add_column("Blocker", style="dim")

        for p in diff:
            score = p["health_score"] or 0
            color = "green" if p["status_label"] == "HEALTHY" else "yellow" if p["status_label"] == "OK" else "red"
            delta_str = f"+{p['delta_from_avg']}" if p["delta_from_avg"] >= 0 else str(p["delta_from_avg"])
            table.add_row(
                p["name"],
                f"[{color}]{score}[/{color}]",
                f"{p['calculated_roi']:.1f}" if p["calculated_roi"] else "—",
                f"[{color}]{p['status_label']}[/{color}]",
                delta_str,
                (p["active_blocker"] or "—")[:50],
            )

        console.print(table)


if __name__ == "__main__":
    app()



