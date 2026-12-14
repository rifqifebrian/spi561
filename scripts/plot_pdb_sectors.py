#!/usr/bin/env python3
"""Line charts of Indonesia's GDP by industry (lapangan usaha), one panel per sector.

Reads the combined BPS table written by combine_pdb_lapangan_usaha.py and draws
small multiples for total GDP and the 17 main sectors (A, B, ..., R,S,T,U):

  <out>_tahunan.png / .pdf      annual (Tahunan), every year BPS has a full-year figure for
  <out>_triwulanan.png / .pdf   quarterly (Triwulan I-IV), up to the latest quarter released

Each panel has its own y-axis, starting at zero, because the sectors differ in
size by two orders of magnitude. Values are shown in Rp triliun (BPS publishes
Milyar Rupiah; 1 triliun = 1,000 milyar).

Usage:
  python3 scripts/plot_pdb_sectors.py \
      --csv data/pdb_lapangan_usaha_2010_2026_harga_konstan_2010.csv \
      --price "constant 2010 prices" --out output/pdb_konstan_2010
"""
import argparse
import csv
import math
import re
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

PERIODS = ["Triwulan I", "Triwulan II", "Triwulan III", "Triwulan IV"]
TOTAL = "C. PRODUK DOMESTIK BRUTO"

# Reference palette (dataviz skill, light mode): one series per panel -> slot 1.
LINE = "#257de0"
SURFACE = "#ffffff"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"


def pick_font():
    names = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Inter", "Arial", "Liberation Sans", "DejaVu Sans"):
        if name in names:
            return name
    return "sans-serif"


def read_table(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    header, body = rows[0], rows[1:]
    years = sorted({h.split(" ", 1)[0] for h in header[2:]})
    table = {}
    for row in body:
        values = {}
        for h, v in zip(header[2:], row[2:]):
            year, period = h.split(" ", 1)
            values[(year, period)] = float(v) / 1000 if v != "" else None  # milyar -> triliun
        table[row[1]] = values
    return years, table


def main_sectors(table):
    sectors = [name for name in table
               if re.match(r"^[A-Z](,[A-Z])*\. ", name) and not name.isupper()]
    if TOTAL not in table:
        raise SystemExit(f"'{TOTAL}' row not found")
    return [TOTAL] + sectors


def panel_title(name):
    if name == TOTAL:
        return "Produk Domestik Bruto (total GDP)"
    return textwrap.fill(name, 44)


def fmt_value(v):
    return f"{v:,.0f}" if v >= 100 else f"{v:,.1f}"


def style_axis(ax, ymax, font):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, linewidth=0.6, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", colors=INK_2, labelsize=8, length=0, pad=3)
    ax.tick_params(axis="x", length=3, color=AXIS)
    ax.set_ylim(0, ymax * 1.12 if ymax > 0 else 1)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]))
    decimals = 0 if ymax >= 20 else 1
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.{decimals}f}"))
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontfamily(font)


def draw(sectors, series, subtitle_for, xticks, xlim, lw, title, subtitle, source, path, font):
    ncol = 3
    nrow = math.ceil(len(sectors) / ncol)
    height = 2.75 * nrow + 2.0
    fig, axes = plt.subplots(nrow, ncol, figsize=(13.5, height), facecolor=SURFACE)
    fig.subplots_adjust(left=0.05, right=0.985, top=1 - 2.0 / height,
                        bottom=0.75 / height, hspace=0.95, wspace=0.22)
    for ax, name in zip(axes.flat, sectors):
        xs, ys = series[name]
        ax.plot(xs, ys, color=LINE, linewidth=lw, solid_joinstyle="round",
                solid_capstyle="round", zorder=3)
        ax.plot(xs[-1], ys[-1], marker="o", markersize=6, color=LINE,
                markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=4)
        style_axis(ax, max(ys), font)
        ax.set_xlim(*xlim)
        ax.set_xticks(xticks)
        ax.set_xticklabels([str(int(t)) for t in xticks])
        ax.text(0, 1.17, panel_title(name), transform=ax.transAxes, ha="left", va="bottom",
                fontsize=9.5, color=INK, fontweight="semibold", fontfamily=font,
                linespacing=1.15)
        ax.text(0, 1.05, subtitle_for(name), transform=ax.transAxes, ha="left", va="bottom",
                fontsize=8, color=INK_2, fontfamily=font)
    for ax in list(axes.flat)[len(sectors):]:
        ax.set_visible(False)

    fig.text(0.05, 1 - 0.35 / height, title, ha="left", va="top", fontsize=15,
             color=INK, fontweight="semibold", fontfamily=font)
    fig.text(0.05, 1 - 0.72 / height, subtitle, ha="left", va="top", fontsize=9.5,
             color=INK_2, fontfamily=font, linespacing=1.4)
    fig.text(0.05, 0.15 / height, source, ha="left", va="bottom", fontsize=8,
             color=INK_2, fontfamily=font)
    for ext in ("png", "pdf"):
        fig.savefig(f"{path}.{ext}", dpi=200, facecolor=SURFACE)
    plt.close(fig)
    print(f"wrote {path}.png and {path}.pdf")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default="data/pdb_lapangan_usaha_2010_2026_harga_konstan_2010.csv")
    ap.add_argument("--price", default="constant 2010 prices",
                    help="price basis, for the chart title")
    ap.add_argument("--out", default="output/pdb_konstan_2010",
                    help="output path prefix; _tahunan and _triwulanan are appended")
    args = ap.parse_args()

    font = pick_font()
    plt.rcParams["font.family"] = font
    years, table = read_table(args.csv)
    sectors = main_sectors(table)
    source = ("Source: BPS, [Seri 2010] PDB Menurut Lapangan Usaha (Milyar Rupiah), yearly tables "
              f"{years[0]}-{years[-1]}, combined in {args.csv.rsplit('/', 1)[-1]}.")

    # Annual: years with a full-year figure for every sector.
    full_years = [y for y in years
                  if all(table[s][(y, "Tahunan")] is not None for s in sectors)]
    missing = [y for y in years if y not in full_years]
    first, last = full_years[0], full_years[-1]
    annual = {s: ([int(y) for y in full_years], [table[s][(y, "Tahunan")] for y in full_years])
              for s in sectors}

    def annual_sub(name):
        ys = annual[name][1]
        n = len(ys) - 1
        cagr = (ys[-1] / ys[0]) ** (1 / n) - 1
        return (f"{first}: {fmt_value(ys[0])}   {last}: {fmt_value(ys[-1])}   "
                f"avg growth {cagr * 100:.1f}%/yr")

    note = ""
    if missing:
        released = [p.replace("Triwulan ", "") for p in PERIODS
                    if table[TOTAL][(missing[-1], p)] is not None]
        note = (f" {', '.join(missing)} not shown: BPS has not released a full-year figure"
                + (f" (Triwulan {', '.join(released)} only; see the quarterly chart)."
                   if released else "."))
    step = 5 if int(last) - int(first) >= 10 else 2
    ticks = list(range(int(first), int(last) + 1, step))
    if ticks[-1] != int(last):
        ticks.append(int(last))
    draw(sectors, annual, annual_sub, ticks, (int(first) - 0.4, int(last) + 0.4), 1.6,
         f"Indonesia: GDP by industry at {args.price}, {first}-{last}",
         "Annual GDP (Tahunan), Rp triliun. Each panel has its own y-axis, starting at zero; "
         "avg growth is the compound annual rate.\n" + note.strip(),
         source, f"{args.out}_tahunan", font)

    # Quarterly: every quarter released, up to the latest.
    points = [(y, q) for y in years for q in range(4)
              if all(table[s][(y, PERIODS[q])] is not None for s in sectors)]
    quarterly = {s: ([int(y) + q / 4 for y, q in points],
                     [table[s][(y, PERIODS[q])] for y, q in points]) for s in sectors}
    (ly, lq), (py, pq) = points[-1], points[-5]
    latest = f"{ly} Q{lq + 1}"

    def quarterly_sub(name):
        ys = quarterly[name][1]
        yoy = (ys[-1] / ys[-5] - 1) * 100
        return f"{latest}: {fmt_value(ys[-1])}   vs {py} Q{pq + 1}: {yoy:+.1f}%"

    q0 = int(points[0][0])
    qticks = list(range(q0, int(ly) + 1, 4))
    if qticks[-1] != int(ly):
        qticks.append(int(ly))
    draw(sectors, quarterly, quarterly_sub, qticks, (q0 - 0.3, int(ly) + 1), 1.2,
         f"Indonesia: quarterly GDP by industry at {args.price}, {points[0][0]} Q1-{latest}",
         "Quarterly GDP (Triwulan), Rp triliun. Each panel has its own y-axis, starting at zero. "
         "The percentage compares the latest quarter with the same quarter a year earlier.",
         source, f"{args.out}_triwulanan", font)


if __name__ == "__main__":
    main()
