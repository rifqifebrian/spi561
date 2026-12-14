#!/usr/bin/env python3
"""Combine yearly BPS "PDB Menurut Lapangan Usaha (Seri 2010)" workbooks.

Each input workbook (one per year, as downloaded from bps.go.id) has one sheet:
rows 6+ hold the industries (lapangan usaha), columns B-F hold
Harga Konstan 2010 (Triwulan I-IV, Tahunan) and columns G-K hold Harga Berlaku.
Values are in Milyar Rupiah and stored as text; "-" marks a figure that BPS has
not yet released.

This script writes two datasets, one per price basis, with the industries as
rows and Year x Triwulan as columns, in the order the years run:

  <out>.xlsx              sheets "Harga Konstan 2010" and "Harga Berlaku"
  <out>_harga_konstan_2010.csv
  <out>_harga_berlaku.csv

Usage:
  python3 scripts/combine_pdb_lapangan_usaha.py FILE.xlsx [FILE.xlsx ...] \
      --out data/pdb_lapangan_usaha_2022_2026
"""
import argparse
import csv
import re
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PERIODS = ["Triwulan I", "Triwulan II", "Triwulan III", "Triwulan IV", "Tahunan"]
# (price basis as written in row 3, first column of its block, sheet name)
BASES = [
    ("Harga Konstan 2010", 2, "Harga Konstan 2010", "harga_konstan_2010"),
    ("Harga Berlaku", 7, "Harga Berlaku", "harga_berlaku"),
]
FIRST_DATA_ROW = 6
UNIT = "Milyar Rupiah"


def to_number(value, where):
    if value is None:
        return None
    text = str(value).strip()
    if text in ("", "-", "…", "..."):
        return None
    if not re.fullmatch(r"-?\d+(\.\d+)?", text):
        sys.exit(f"{where}: unexpected value {value!r}")
    return float(text)


def read_year(path):
    ws = load_workbook(path, read_only=False).active
    labels = []
    for row in range(FIRST_DATA_ROW, ws.max_row + 1):
        label = ws.cell(row, 1).value
        if label is None or str(label).strip() == "":
            break
        labels.append(str(label).strip())

    year = None
    blocks = {}
    for basis, col, _, _ in BASES:
        head = str(ws.cell(3, col).value or "").strip()
        if head != basis:
            sys.exit(f"{path}: expected '{basis}' in row 3, column {col}, found {head!r}")
        y = str(ws.cell(4, col).value or "").strip()
        if year is None:
            year = y
        elif y != year:
            sys.exit(f"{path}: the two price blocks give different years ({year}, {y})")
        periods = [str(ws.cell(5, col + i).value or "").strip() for i in range(5)]
        if periods != PERIODS:
            sys.exit(f"{path}: unexpected period headers {periods}")
        blocks[basis] = [
            [
                to_number(ws.cell(FIRST_DATA_ROW + r, col + i).value,
                          f"{path} {get_column_letter(col + i)}{FIRST_DATA_ROW + r}")
                for i in range(5)
            ]
            for r in range(len(labels))
        ]
    if not re.fullmatch(r"\d{4}", year or ""):
        sys.exit(f"{path}: could not read the year from row 4 ({year!r})")
    return year, labels, blocks


def check_annual(year, labels, values, basis):
    """Warn where Tahunan differs from the sum of the quarters by more than rounding."""
    for label, row in zip(labels, values):
        if None in row:
            continue
        diff = abs(sum(row[:4]) - row[4])
        if diff > 0.5:
            print(f"note: {year} {basis} '{label}': quarters sum to "
                  f"{sum(row[:4]):,.1f}, Tahunan is {row[4]:,.1f}", file=sys.stderr)


def write_sheet(ws, basis, years, labels, data, sources):
    font = Font(name="Arial", size=10)
    bold = Font(name="Arial", size=10, bold=True)
    head_fill = PatternFill("solid", start_color="D9E1F2")
    thin = Side(style="thin", color="A6A6A6")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws["A1"] = f"PDB Menurut Lapangan Usaha (Seri 2010), {basis}, {UNIT}"
    ws["A1"].font = Font(name="Arial", size=12, bold=True)
    ws["A2"] = ("Sumber: BPS, tabel 'PDB Menurut Lapangan Usaha Seri 2010', "
                f"file tahunan {years[0]}-{years[-1]} digabung. "
                "Sel kosong = angka belum dirilis BPS (tertulis '-' di file sumber).")
    ws["A2"].font = Font(name="Arial", size=9, italic=True)

    ws.cell(4, 1, "No").font = bold
    ws.cell(4, 2, "Lapangan Usaha").font = bold
    ws.merge_cells(start_row=4, start_column=1, end_row=5, end_column=1)
    ws.merge_cells(start_row=4, start_column=2, end_row=5, end_column=2)
    col = 3
    for year in years:
        ws.cell(4, col, year).font = bold
        ws.merge_cells(start_row=4, start_column=col, end_row=4, end_column=col + 4)
        for i, period in enumerate(PERIODS):
            ws.cell(5, col + i, period).font = bold
        col += 5
    last_col = col - 1
    for r in (4, 5):
        for c in range(1, last_col + 1):
            cell = ws.cell(r, c)
            cell.fill = head_fill
            cell.alignment = centre
            cell.border = box

    for r, label in enumerate(labels):
        row = 6 + r
        ws.cell(row, 1, r + 1).font = font
        is_total = label.isupper() or re.match(r"^[A-Z](,[A-Z])*\. ", label) is not None
        ws.cell(row, 2, label).font = bold if is_total else font
        col = 3
        for year in years:
            for i in range(5):
                cell = ws.cell(row, col + i, data[year][r][i])
                cell.number_format = "#,##0.0"
                cell.font = bold if is_total else font
            col += 5
        for c in range(1, last_col + 1):
            ws.cell(row, c).border = box

    note_row = 6 + len(labels) + 1
    ws.cell(note_row, 1, "Catatan").font = bold
    notes = [
        f"Satuan: {UNIT}. Angka diambil apa adanya dari file BPS; Tahunan adalah angka "
        "tahunan BPS, bukan jumlah triwulan yang dihitung ulang.",
        "Urutan dan nama baris sama dengan file sumber. Baris 'A. NILAI TAMBAH BRUTO', "
        "'B. PAJAK DIKURANG SUBSIDI' dan 'C. PRODUK DOMESTIK BRUTO' adalah agregat, bukan "
        "kategori lapangan usaha A-C.",
        "File sumber: " + "; ".join(f"{y}: {sources[y]}" for y in years),
    ]
    for i, text in enumerate(notes):
        ws.cell(note_row + 1 + i, 1, text).font = Font(name="Arial", size=9)

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 62
    for c in range(3, last_col + 1):
        ws.column_dimensions[get_column_letter(c)].width = 13
    ws.row_dimensions[5].height = 28
    ws.freeze_panes = "C6"


def write_csv(path, years, labels, data):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["no", "lapangan_usaha"] + [f"{y} {p}" for y in years for p in PERIODS])
        for r, label in enumerate(labels):
            row = [r + 1, label]
            for y in years:
                row += ["" if v is None else f"{v:.1f}" for v in data[y][r]]
            w.writerow(row)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="yearly BPS workbooks")
    ap.add_argument("--out", required=True,
                    help="output path without extension, e.g. data/pdb_lapangan_usaha_2022_2026")
    args = ap.parse_args()

    labels = None
    per_basis = {basis: {} for basis, *_ in BASES}
    sources = {}
    for path in args.files:
        year, these_labels, blocks = read_year(path)
        if year in sources:
            sys.exit(f"year {year} appears twice ({sources[year]}, {path})")
        if labels is None:
            labels = these_labels
        elif these_labels != labels:
            diff = [(i + FIRST_DATA_ROW, a, b) for i, (a, b) in enumerate(zip(labels, these_labels)) if a != b]
            sys.exit(f"{path}: industry rows differ from the first file "
                     f"({len(these_labels)} vs {len(labels)} rows; first differences {diff[:3]})")
        sources[year] = path.replace("\\", "/").rsplit("/", 1)[-1]
        for basis, *_ in BASES:
            per_basis[basis][year] = blocks[basis]
            check_annual(year, labels, blocks[basis], basis)

    years = sorted(sources)
    wb = Workbook()
    wb.remove(wb.active)
    for basis, _, sheet, suffix in BASES:
        write_sheet(wb.create_sheet(sheet), basis, years, labels, per_basis[basis], sources)
        write_csv(f"{args.out}_{suffix}.csv", years, labels, per_basis[basis])
    wb.save(f"{args.out}.xlsx")
    print(f"wrote {args.out}.xlsx and 2 CSV files: {len(labels)} rows, years {', '.join(years)}")


if __name__ == "__main__":
    main()
