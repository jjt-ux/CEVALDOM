"""
Cevaldom OTC Scraper → BigQuery
Scrapes all 5 OTC tabs daily and appends rows to a BigQuery table.
Also saves Excel and sends by email (via GitHub Actions).

Requirements:
    pip install playwright openpyxl google-cloud-bigquery
    python -m playwright install chromium
"""

import asyncio
import json
import os
from datetime import datetime, date
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ── BigQuery config ──────────────────────────────────────────────────────────
BQ_PROJECT   = os.environ.get("BQ_PROJECT", "your-gcp-project-id")
BQ_DATASET   = os.environ.get("BQ_DATASET", "cevaldom")
BQ_TABLE     = os.environ.get("BQ_TABLE",   "otc_operaciones")
# ─────────────────────────────────────────────────────────────────────────────

URL  = "https://www.cevaldom.com/mercado/otc/"
TABS = ["CONTADO", "A PLAZO", "ESTRUCTURADA", "PRÉSTAMO", "REPORTO"]
SDQ  = ZoneInfo("America/Santo_Domingo")

COLUMNS = [
    "EMISOR", "NEMOTECNICO", "ISIN", "MONTO NOMINAL", "MONEDA",
    "CANTIDAD VALORES", "YIELD", "PRECIO LIMPIO", "FECHA PACTO",
    "HORA PACTO", "REGISTRO OTC", "MERCADO", "FECHA LIQUIDACIÓN",
    "TIPO OPERACION", "ESTADO",
]

# BigQuery schema  (all strings except the two typed cols added by the scraper)
BQ_SCHEMA = [
    {"name": "scrape_date",       "type": "DATE",      "mode": "REQUIRED"},
    {"name": "scrape_timestamp",  "type": "TIMESTAMP", "mode": "REQUIRED"},
    {"name": "tipo_tabla",        "type": "STRING",    "mode": "REQUIRED"},
    {"name": "emisor",            "type": "STRING",    "mode": "NULLABLE"},
    {"name": "nemotecnico",       "type": "STRING",    "mode": "NULLABLE"},
    {"name": "isin",              "type": "STRING",    "mode": "NULLABLE"},
    {"name": "monto_nominal",     "type": "STRING",    "mode": "NULLABLE"},
    {"name": "moneda",            "type": "STRING",    "mode": "NULLABLE"},
    {"name": "cantidad_valores",  "type": "STRING",    "mode": "NULLABLE"},
    {"name": "yield_valor",       "type": "STRING",    "mode": "NULLABLE"},
    {"name": "precio_limpio",     "type": "STRING",    "mode": "NULLABLE"},
    {"name": "fecha_pacto",       "type": "STRING",    "mode": "NULLABLE"},
    {"name": "hora_pacto",        "type": "STRING",    "mode": "NULLABLE"},
    {"name": "registro_otc",      "type": "STRING",    "mode": "NULLABLE"},
    {"name": "mercado",           "type": "STRING",    "mode": "NULLABLE"},
    {"name": "fecha_liquidacion", "type": "STRING",    "mode": "NULLABLE"},
    {"name": "tipo_operacion",    "type": "STRING",    "mode": "NULLABLE"},
    {"name": "estado",            "type": "STRING",    "mode": "NULLABLE"},
]

COL_MAP = {
    "EMISOR":             "emisor",
    "NEMOTECNICO":        "nemotecnico",
    "ISIN":               "isin",
    "MONTO NOMINAL":      "monto_nominal",
    "MONEDA":             "moneda",
    "CANTIDAD VALORES":   "cantidad_valores",
    "YIELD":              "yield_valor",
    "PRECIO LIMPIO":      "precio_limpio",
    "FECHA PACTO":        "fecha_pacto",
    "HORA PACTO":         "hora_pacto",
    "REGISTRO OTC":       "registro_otc",
    "MERCADO":            "mercado",
    "FECHA LIQUIDACIÓN":  "fecha_liquidacion",
    "TIPO OPERACION":     "tipo_operacion",
    "ESTADO":             "estado",
}


# ── Scraper ──────────────────────────────────────────────────────────────────

async def get_tab_data(page, tab_label: str) -> list[dict]:
    buttons = await page.query_selector_all("button, .tab-button, [role='tab'], li")
    for btn in buttons:
        text = (await btn.inner_text()).strip().upper()
        if tab_label.upper() in text:
            await btn.click()
            await asyncio.sleep(1.5)
            break

    all_rows = []
    page_num  = 1

    while True:
        await asyncio.sleep(0.8)

        if page_num == 1:
            try:
                sel = await page.query_selector("select")
                if sel:
                    await sel.select_option("50")
                    await asyncio.sleep(1)
            except Exception:
                pass

        rows = await page.evaluate("""
            () => {
                const tables = document.querySelectorAll('table');
                if (!tables.length) return [];
                let target = null;
                for (const t of tables) { if (t.offsetParent !== null) target = t; }
                if (!target) target = tables[tables.length - 1];
                return Array.from(target.querySelectorAll('tbody tr'))
                    .map(tr => Array.from(tr.querySelectorAll('td'))
                        .map(td => td.innerText.trim()))
                    .filter(r => r.length > 0);
            }
        """)

        if not rows:
            break
        if len(rows) == 1 and any(
            kw in rows[0][0].lower()
            for kw in ["no hay", "no data", "sin datos", "contenido"]
        ):
            break

        for row in rows:
            record = {col: (row[i] if i < len(row) else "") for i, col in enumerate(COLUMNS)}
            all_rows.append(record)

        try:
            nxt = await page.query_selector(
                "button[aria-label='Next'], .pagination-next, [title='Next'], "
                "button:has-text('›'), button:has-text('»'), button:has-text('>')"
            )
            if nxt and await nxt.get_attribute("disabled") is None:
                await nxt.click()
                page_num += 1
            else:
                break
        except Exception:
            break

    return all_rows


async def scrape_all() -> dict[str, list[dict]]:
    all_data = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()
        print(f"Loading {URL} …")
        await page.goto(URL, wait_until="networkidle", timeout=45000)
        await asyncio.sleep(3)

        for tab in TABS:
            print(f"  → {tab}", end="", flush=True)
            try:
                data = await get_tab_data(page, tab)
                all_data[tab] = data
                print(f"  {len(data)} rows")
            except Exception as e:
                print(f"  ⚠ {e}")
                all_data[tab] = []

        await browser.close()
    return all_data


# ── BigQuery ─────────────────────────────────────────────────────────────────

def ensure_table(client, table_ref):
    """Create the table if it doesn't exist yet."""
    from google.cloud import bigquery
    from google.api_core.exceptions import NotFound

    try:
        client.get_table(table_ref)
        print("  BigQuery table already exists.")
    except NotFound:
        schema = [
            bigquery.SchemaField(f["name"], f["type"], mode=f["mode"])
            for f in BQ_SCHEMA
        ]
        table = bigquery.Table(table_ref, schema=schema)
        # Partition by scrape_date for efficient queries
        table.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY,
            field="scrape_date",
        )
        client.create_table(table)
        print("  ✅ BigQuery table created.")


def upload_to_bigquery(all_data: dict[str, list[dict]]):
    from google.cloud import bigquery

    client    = client = bigquery.Client(project=BQ_PROJECT)
    table_ref = f"{BQ_PROJECT}.{BQ_DATASET}.{BQ_TABLE}"

    ensure_table(client, table_ref)

    now            = datetime.now(tz=SDQ)
    scrape_date    = now.date().isoformat()
    scrape_ts      = now.isoformat()

    rows_to_insert = []
    for tab, records in all_data.items():
        for rec in records:
            row = {
                "scrape_date":      scrape_date,
                "scrape_timestamp": scrape_ts,
                "tipo_tabla":       tab,
            }
            for col, bq_col in COL_MAP.items():
                row[bq_col] = rec.get(col, "") or None
            rows_to_insert.append(row)

    if not rows_to_insert:
        print("  No rows to insert.")
        return

    errors = client.insert_rows_json(table_ref, rows_to_insert)
    if errors:
        print(f"  ⚠ BigQuery insert errors: {errors}")
    else:
        print(f"  ✅ Inserted {len(rows_to_insert)} rows into {table_ref}")


# ── Excel export ─────────────────────────────────────────────────────────────

def style_header(ws, row_num, num_cols, fill_color="1F4E79"):
    fill = PatternFill("solid", fgColor=fill_color)
    font = Font(bold=True, color="FFFFFF", size=10)
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.fill, cell.font = fill, font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def write_sheet(wb, tab_name, data):
    ws = wb.create_sheet(title=tab_name[:31])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(COLUMNS))
    t = ws.cell(row=1, column=1)
    t.value     = f"Mercado OTC – {tab_name}  |  {datetime.today().strftime('%d/%m/%Y')}"
    t.font      = Font(bold=True, size=12, color="FFFFFF")
    t.fill      = PatternFill("solid", fgColor="0D3B6E")
    t.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22

    for col_idx, col_name in enumerate(COLUMNS, 1):
        ws.cell(row=2, column=col_idx, value=col_name)
    style_header(ws, 2, len(COLUMNS))
    ws.row_dimensions[2].height = 30

    thin   = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    alt    = PatternFill("solid", fgColor="D6E4F0")

    if data:
        for r_idx, rec in enumerate(data, 3):
            for c_idx, col in enumerate(COLUMNS, 1):
                cell = ws.cell(row=r_idx, column=c_idx, value=rec.get(col, ""))
                cell.border    = border
                cell.alignment = Alignment(vertical="center")
                if r_idx % 2 == 0:
                    cell.fill = alt
    else:
        ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=len(COLUMNS))
        ws.cell(row=3, column=1, value="Sin operaciones.").font = Font(italic=True, color="808080")

    widths = {
        "EMISOR": 28, "NEMOTECNICO": 18, "ISIN": 20, "MONTO NOMINAL": 18,
        "MONEDA": 10, "CANTIDAD VALORES": 16, "YIELD": 10, "PRECIO LIMPIO": 14,
        "FECHA PACTO": 14, "HORA PACTO": 12, "REGISTRO OTC": 22, "MERCADO": 12,
        "FECHA LIQUIDACIÓN": 16, "TIPO OPERACION": 16, "ESTADO": 12,
    }
    for c_idx, col in enumerate(COLUMNS, 1):
        ws.column_dimensions[get_column_letter(c_idx)].width = widths.get(col, 14)

    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(COLUMNS))}{2 + max(len(data), 1)}"


def build_excel(all_data: dict[str, list[dict]], output_file: str):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Summary sheet
    ws_sum = wb.create_sheet(title="RESUMEN", index=0)
    ws_sum.merge_cells("A1:B1")
    c = ws_sum["A1"]
    c.value     = f"Cevaldom OTC – {datetime.today().strftime('%d/%m/%Y %H:%M')}"
    c.font      = Font(bold=True, size=13, color="FFFFFF")
    c.fill      = PatternFill("solid", fgColor="0D3B6E")
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws_sum.row_dimensions[1].height = 24

    for col_idx, h in enumerate(["Tipo de Operación", "Registros"], 1):
        cell = ws_sum.cell(row=2, column=col_idx, value=h)
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor="1F4E79")
        cell.alignment = Alignment(horizontal="center")

    total = 0
    for r, tab in enumerate(TABS, 3):
        count = len(all_data.get(tab, []))
        total += count
        ws_sum.cell(row=r, column=1, value=tab)
        ws_sum.cell(row=r, column=2, value=count)

    last = 3 + len(TABS)
    ws_sum.cell(row=last, column=1, value="TOTAL").font = Font(bold=True)
    ws_sum.cell(row=last, column=2, value=total).font  = Font(bold=True)
    ws_sum.column_dimensions["A"].width = 22
    ws_sum.column_dimensions["B"].width = 14

    for tab in TABS:
        write_sheet(wb, tab, all_data.get(tab, []))

    wb.save(output_file)
    print(f"  ✅ Excel saved: {output_file}")


# ── Main ─────────────────────────────────────────────────────────────────────

async def main():
    timestamp   = datetime.today().strftime("%Y%m%d_%H%M")
    output_file = f"cevaldom_otc_{timestamp}.xlsx"

    # 1. Scrape
    all_data = await scrape_all()

    # 2. Upload to BigQuery
    print("\nUploading to BigQuery…")
    try:
        upload_to_bigquery(all_data)
    except Exception as e:
        print(f"  ⚠ BigQuery upload failed: {e}")
        print("  (Excel will still be generated and emailed)")

    # 3. Build Excel (for email attachment + archive)
    print("\nBuilding Excel…")
    build_excel(all_data, output_file)

    total = sum(len(v) for v in all_data.values())
    print(f"\n✅ Done. Total rows scraped: {total}")


if __name__ == "__main__":
    asyncio.run(main())
