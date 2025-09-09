# path: meddpicc/cli.py
from __future__ import annotations
import csv
from pathlib import Path
import click
from flask import Flask
from .services import import_rows
from .xlsx_import import parse_xlsx

def register_cli(app: Flask) -> None:
    @app.cli.command("import-csv")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False))
    def import_csv(path: str):
        """Import deals from a CSV file."""
        p = Path(path)
        with p.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            summary = import_rows(reader)
        click.echo(f"Imported: {summary}")

    @app.cli.command("import-xlsx")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False))
    @click.option("--sheet", default="All Opportunities", show_default=True)
    def import_xlsx(path: str, sheet: str):
        """Import deals from an XLSX workbook."""
        rows = parse_xlsx(Path(path), sheet_name=sheet)
        summary = import_rows(rows)
        click.echo(f"Imported: {summary}")
