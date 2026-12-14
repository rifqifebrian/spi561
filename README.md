# SPI561: Comparative Political Economy of Development
Comparative political economy of development between Vietnam, Malaysia, and Indonesia

## GDP growth analysis

`scripts/find_high_growth_countries.py` finds countries whose GDP growth
(annual %, World Bank indicator `NY.GDP.MKTP.KD.ZG`) stayed above a given
threshold for every year in a given range. Data lives in `data/` and was
sourced from the [World Bank World Development Indicators](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG).

```
python3 scripts/find_high_growth_countries.py --start 2010 --end 2018 --threshold 5
```

## Input-Output bubble charts (Indonesia, Malaysia, Thailand, Viet Nam)

`scripts/io_bubble_charts.R` reads one or more ADB country *Input-Output
Tables* workbooks (`<country>-tables-as-of-june-2023.xlsx`, one sheet per year,
2000 and 2007-2022) and draws, for every country and year, the 35x35
inter-industry block as a bubble matrix: y = supplying industry,
x = purchasing industry, circle area = transaction value ($ million).
The country is read from the sheet titles and the year from each workbook's
Table of Contents.

```
Rscript scripts/io_bubble_charts.R \
  indonesia-tables-as-of-june-2023.xlsx malaysia-tables-as-of-june-2023.xlsx \
  thailand-tables-as-of-june-2023.xlsx viet-nam-tables-as-of-june-2023.xlsx \
  --out output/io_bubble_charts
```

For each country it writes one PNG per year, a multi-page PDF with all years,
and a long-format CSV, prefixed with the country (e.g.
`io_bubble_thailand_2022.png`). By default each country's years share one size
scale; `--shared-scale` puts every country and year on one scale (to compare
countries), and `--per-year-scale` scales each chart to its own maximum.
Requires the `readxl` and `ggplot2` R packages.

## Export basket treemap (Atlas of Economic Complexity style)

`scripts/export_treemap.py` turns a UN Comtrade export download (one reporter,
one year, partner = World, HS at 2/4/6 digits) into a self-contained
interactive HTML page in the style of the Harvard Atlas of Economic
Complexity: a treemap of exports by HS4 product grouped into sectors (click a
sector to see its HS6 products), sector shares, concentration figures and the
top 20 HS6 products. The page template is `scripts/export_treemap_template.html`.

```
python3 scripts/export_treemap.py data/comtrade_malaysia_exports_1989_hs6.csv \
  --out output/malaysia_exports_1989.html
```

`data/comtrade_malaysia_exports_1989_hs6.csv` holds Malaysia's 1989 exports
(HS 1992). Complexity indices (ECI, PCI, RCA, product space) need every
country's exports for the same year and are not computed.

## Export tables by SITC product (Malaysia, Indonesia, 1964-2024)

`scripts/export_share_tables.R` reads `data/export_sitc2.csv` (Harvard Atlas
of Economic Complexity, SITC Rev. 2 two-digit divisions) and writes LaTeX
tables with, for every product and year, the export value (US$ million) and
its share of the country's total goods exports. Divisions are grouped under
their bold 1-digit SITC section with a subtotal; the last row is total
exports. Each country gets one landscape `longtable` per block of about five
years. Product names come from `data/sitc2_names.csv`.

```
Rscript scripts/export_share_tables.R
cd output && pdflatex export_share_document.tex
```

`output/export_share_tables.tex` holds only the tables, so you can `\input`
it into your own document (it needs `array`, `booktabs`, `longtable` and
`pdflscape`). `output/export_share_document.tex` is a minimal wrapper that
compiles them. Edit the settings at the top of the script to add Viet Nam or
change the years. Requires the `dplyr`, `tidyr` and `readr` R packages.

## Indonesia GDP by industry, quarterly (BPS, 2010-2026)

`scripts/combine_pdb_lapangan_usaha.py` combines the yearly BPS workbooks
*[Seri 2010] PDB Menurut Lapangan Usaha* (one file per year, Milyar Rupiah)
into two datasets: one at **Harga Konstan 2010** (constant 2010 prices) and
one at **Harga Berlaku** (current prices). In each, the 65 industry rows
(*lapangan usaha*, in BPS's order and wording) run down the side and every
year's Triwulan I-IV and Tahunan run across.

```
python3 scripts/combine_pdb_lapangan_usaha.py \
  Seri_2010_PDB_Menurut_Lapangan_Usaha_Seri_2010__20*.xlsx \
  --out data/pdb_lapangan_usaha_2010_2026
```

It writes `data/pdb_lapangan_usaha_2010_2026.xlsx` (sheets `Harga Konstan 2010`
and `Harga Berlaku`) and the same two tables as CSV,
`data/pdb_lapangan_usaha_2010_2026_harga_konstan_2010.csv` and
`data/pdb_lapangan_usaha_2010_2026_harga_berlaku.csv`. Figures are copied
as published; *Tahunan* is BPS's annual figure, not a re-summed one. A
figure BPS has not released yet (`-` in the source, as for 2026 Triwulan IV
and Tahunan) is left empty. The script stops if the files' industry rows or
headers differ.

### Line charts by sector

`scripts/plot_pdb_sectors.py` draws one line chart per main sector (the 17
lettered *lapangan usaha*, plus total GDP) from the combined table, at
constant 2010 prices by default, in Rp triliun. Each panel has its own y-axis,
starting at zero.

```
python3 scripts/plot_pdb_sectors.py \
  --csv data/pdb_lapangan_usaha_2010_2026_harga_konstan_2010.csv \
  --price "constant 2010 prices" --out output/pdb_konstan_2010
```

It writes `output/pdb_konstan_2010_tahunan.png`/`.pdf` (annual, with each
sector's compound average growth) and `output/pdb_konstan_2010_triwulanan.png`/`.pdf`
(quarterly, with the latest quarter's change on a year earlier). The annual
chart stops at the last year BPS has a full-year figure for (2025 at the
moment); the quarterly one runs to the latest quarter released. Requires
`matplotlib`.
