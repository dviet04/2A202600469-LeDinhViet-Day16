from __future__ import annotations
import json
from pathlib import Path
import typer
from rich import print
from rich.progress import Progress

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not required for mock mode

from src.reflexion_lab.agents import ReActAgent, ReflexionAgent, LATSAgent
from src.reflexion_lab.reporting import build_report, save_report
from src.reflexion_lab.utils import load_dataset, save_jsonl
app = typer.Typer(add_completion=False)

@app.command()
def main(dataset: str = "data/hotpot_mini.json", out_dir: str = "outputs/sample_run", reflexion_attempts: int = 3, lats_attempts: int = 3) -> None:
    examples = load_dataset(dataset)
    print(f"[blue]📊 Loaded {len(examples)} examples from {dataset}[/blue]\n")

    react = ReActAgent()
    reflexion = ReflexionAgent(max_attempts=reflexion_attempts)
    lats = LATSAgent(max_attempts=lats_attempts)

    # Run ReAct with progress
    print("[cyan]🤖 Running ReAct Agent...[/cyan]")
    react_records = []
    with Progress() as progress:
        task = progress.add_task("[cyan]ReAct", total=len(examples))
        for idx, example in enumerate(examples, 1):
            print(f"  [{idx}/{len(examples)}] QID: {example.qid} | {example.question[:60]}...")
            record = react.run(example)
            react_records.append(record)
            progress.update(task, advance=1)

    # Run Reflexion with progress
    print(f"\n[cyan]🧠 Running Reflexion Agent (max {reflexion_attempts} attempts)...[/cyan]")
    reflexion_records = []
    with Progress() as progress:
        task = progress.add_task("[magenta]Reflexion", total=len(examples))
        for idx, example in enumerate(examples, 1):
            print(f"  [{idx}/{len(examples)}] QID: {example.qid} | {example.question[:60]}...")
            record = reflexion.run(example)
            reflexion_records.append(record)
            progress.update(task, advance=1)

    # Run LATS with progress
    print(f"\n[cyan]🌳 Running LATS Agent (max {lats_attempts} attempts)...[/cyan]")
    lats_records = []
    with Progress() as progress:
        task = progress.add_task("[green]LATS", total=len(examples))
        for idx, example in enumerate(examples, 1):
            print(f"  [{idx}/{len(examples)}] QID: {example.qid} | {example.question[:60]}...")
            record = lats.run(example)
            lats_records.append(record)
            progress.update(task, advance=1)

    all_records = react_records + reflexion_records + lats_records
    out_path = Path(out_dir)
    save_jsonl(out_path / "react_runs.jsonl", react_records)
    save_jsonl(out_path / "reflexion_runs.jsonl", reflexion_records)
    save_jsonl(out_path / "lats_runs.jsonl", lats_records)
    report = build_report(all_records, dataset_name=Path(dataset).name, mode="mock")
    json_path, md_path = save_report(report, out_path)
    print(f"\n[green]✅ Saved[/green] {json_path}")
    print(f"[green]✅ Saved[/green] {md_path}")
    print(f"\n[yellow]📈 Summary:[/yellow]")
    print(json.dumps(report.summary, indent=2))

if __name__ == "__main__":
    app()
