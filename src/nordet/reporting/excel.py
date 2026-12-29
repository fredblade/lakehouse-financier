"""Management report in Excel (French), with native Excel charts and summary formulas."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from nordet.config import Paths

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(bold=True, color="FFFFFF")
MONEY = "# ##0 $;-# ##0 $"
INTEGER = "# ##0"
PERCENT = "0.0 %"

QUERIES = {
    "cashflow": """
        select strftime(month_start, '%Y-%m') as "Mois",
               sum(transaction_count) as "Transactions",
               round(sum(inflow_cad), 2) as "Entrées",
               round(sum(outflow_cad), 2) as "Sorties",
               round(sum(net_cad), 2) as "Flux net"
        from analytics.mart_monthly_cashflow group by 1 order by 1
    """,
    "risk": """
        select product as "Produit",
               sum(loan_count) as "Prêts",
               round(sum(exposure_cad), 2) as "Encours",
               round(sum(exposure_90_plus_cad), 2) as "Encours 90 j+",
               round(sum(expected_loss_cad), 2) as "Perte attendue",
               sum(expected_loss_cad) / sum(exposure_cad) as "Taux de perte attendue"
        from analytics.mart_portfolio_risk group by 1 order by 1
    """,
    "profitability": """
        select profit_decile as "Décile",
               count(*) as "Clients",
               round(sum(interest_income - funding_cost), 2) as "Marge d'intérêt",
               round(sum(fee_income + interchange_income), 2) as "Frais et interchange",
               round(sum(expected_loss), 2) as "Perte attendue",
               round(sum(profit_cad), 2) as "Contribution"
        from analytics.mart_client_profitability group by 1 order by 1
    """,
    "cohorts": """
        select strftime(cohort_month, '%Y-%m') as cohort, months_since_first as month, retention_rate as rate
        from analytics.mart_cohort_retention
        where months_since_first <= 12
        order by 1, 2
    """,
    "forecast": """
        select strftime(date_day, '%Y-%m-%d') as "Date", forecast as "Prévision",
               low_80 as "Borne basse (80 %)", high_80 as "Borne haute (80 %)"
        from analytics.forecast_daily_volume order by 1
    """,
}


def _table(sheet: Worksheet, frame: pd.DataFrame, formats: dict[str, str] | None = None) -> None:
    sheet.append(list(frame.columns))
    for row in frame.itertuples(index=False):
        sheet.append([None if pd.isna(value) else value for value in row])
    for cell in sheet[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for index, name in enumerate(frame.columns, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = max(14, len(str(name)) + 2)
        if formats and name in formats:
            for row in range(2, len(frame) + 2):
                sheet.cell(row, index).number_format = formats[name]
    sheet.freeze_panes = "B2"


def _chart(chart, sheet: Worksheet, columns: tuple[int, int], rows: int, title: str, anchor: str) -> None:
    data = Reference(sheet, min_col=columns[0], max_col=columns[1], min_row=1, max_row=rows + 1)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=rows + 1))
    chart.title, chart.width, chart.height = title, 24, 11
    # Recent openpyxl versions hide axes unless told otherwise.
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend.position = "b"
    sheet.add_chart(chart, anchor)


def _summary(sheet: Worksheet, months: int, products: int, as_of: str) -> None:
    last = months + 1
    end = products + 1
    lines = [
        ("Indicateur", "Valeur", None),
        ("Données jusqu'au", as_of, None),
        ("Transactions (période complète)", f"=SUM('Flux mensuels'!B2:B{last})", INTEGER),
        ("Flux net cumulé", f"=SUM('Flux mensuels'!E2:E{last})", MONEY),
        ("Sorties du dernier mois", f"='Flux mensuels'!D{last}", MONEY),
        ("Encours de prêts", f"=SUM('Risque'!C2:C{end})", MONEY),
        ("Ratio de prêts en défaut (90 j+)", f"=SUM('Risque'!D2:D{end})/SUM('Risque'!C2:C{end})", PERCENT),
        ("Perte attendue", f"=SUM('Risque'!E2:E{end})", MONEY),
        ("Contribution des clients (12 mois)", "=SUM('Rentabilité'!F2:F11)", MONEY),
    ]
    for label, value, number_format in lines:
        sheet.append([label, value])
        if number_format:
            sheet.cell(sheet.max_row, 2).number_format = number_format
    for cell in sheet[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    sheet.column_dimensions["A"].width = 38
    sheet.column_dimensions["B"].width = 22
    sheet.append([])
    sheet.append(["Institution fictive, données synthétiques. Hypothèses de risque illustratives."])


def _quality_frame(reports: Path) -> pd.DataFrame:
    rows = []
    for path in sorted(reports.glob("run_*.json")):
        run = json.loads(path.read_text("utf-8"))
        for entity, stats in run["silver"].items():
            rows.append(
                {
                    "Lot": run["batch_id"],
                    "Entité": entity,
                    "Lus": stats["read"],
                    "Rejetés": stats["rejected"],
                    "Doublons": stats["duplicates"],
                    "Insérés": stats["inserted"],
                    "Mis à jour": stats["updated"],
                }
            )
    return pd.DataFrame(rows)


def build_report(paths: Paths) -> Path:
    with duckdb.connect(str(paths.warehouse), read_only=True) as db:
        frames = {name: db.execute(query).df() for name, query in QUERIES.items()}
        as_of = str(db.execute("select max(posted_date) from core.fct_transaction").fetchone()[0])[:10]

    book = Workbook()
    summary = book.active
    summary.title = "Sommaire"

    cashflow = frames["cashflow"]
    sheet = book.create_sheet("Flux mensuels")
    _table(sheet, cashflow, {"Transactions": INTEGER, "Entrées": MONEY, "Sorties": MONEY, "Flux net": MONEY})
    _chart(LineChart(), sheet, (3, 5), len(cashflow), "Entrées, sorties et flux net (CAD)", "G2")

    risk = frames["risk"]
    sheet = book.create_sheet("Risque")
    _table(
        sheet,
        risk,
        {
            "Encours": MONEY,
            "Encours 90 j+": MONEY,
            "Perte attendue": MONEY,
            "Taux de perte attendue": PERCENT,
        },
    )
    _chart(BarChart(), sheet, (5, 5), len(risk), "Perte attendue par produit (CAD)", "A8")

    profit = frames["profitability"]
    sheet = book.create_sheet("Rentabilité")
    money_columns = ("Marge d'intérêt", "Frais et interchange", "Perte attendue", "Contribution")
    _table(sheet, profit, dict.fromkeys(money_columns, MONEY))
    _chart(BarChart(), sheet, (6, 6), len(profit), "Contribution par décile de clients (CAD)", "A14")

    matrix = frames["cohorts"].pivot(index="cohort", columns="month", values="rate").reset_index()
    matrix.columns = ["Cohorte", *[f"M+{int(month)}" for month in matrix.columns[1:]]]
    sheet = book.create_sheet("Cohortes")
    _table(sheet, matrix, dict.fromkeys(matrix.columns[1:], PERCENT))
    area = f"B2:{get_column_letter(len(matrix.columns))}{len(matrix) + 1}"
    sheet.conditional_formatting.add(
        area,
        ColorScaleRule(
            start_type="num",
            start_value=0.5,
            start_color="F8CBAD",
            mid_type="num",
            mid_value=0.85,
            mid_color="FFF2CC",
            end_type="num",
            end_value=1,
            end_color="A9D08E",
        ),
    )

    prediction = frames["forecast"]
    sheet = book.create_sheet("Prévision")
    _table(sheet, prediction)
    _chart(LineChart(), sheet, (2, 4), len(prediction), "Transactions prévues par jour", "F2")

    quality = _quality_frame(paths.reports)
    if not quality.empty:
        _table(book.create_sheet("Qualité"), quality)

    _summary(summary, len(cashflow), len(risk), as_of)
    for worksheet in book.worksheets:
        worksheet.page_setup.orientation = "landscape"
        worksheet.page_setup.fitToWidth, worksheet.page_setup.fitToHeight = 1, 0
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True

    paths.reports.mkdir(parents=True, exist_ok=True)
    target = paths.reports / "rapport_gestion.xlsx"
    book.save(target)
    return target
