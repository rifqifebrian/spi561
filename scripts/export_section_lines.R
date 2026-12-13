# =============================================================================
# Line charts of exports by 1-digit SITC (Rev. 2) section, by year,
# for Malaysia and Indonesia. Can also break one section into its 2-digit
# divisions (e.g. section 7 -> divisions 71, 72, ..., 79).
#
# Input : data/export_mys2.csv    (Harvard Atlas download, Malaysia)
#         data/export_idn2.csv    (Harvard Atlas download, Indonesia)
#                                 one row per SITC 2-digit division x year
#         data/export_mys4.csv    (Malaysia, SITC 4-digit subgroups; used only
#                                 to break a 2-digit division into subgroups)
#         data/sitc2_names.csv    (names of SITC sections, divisions and the
#                                 4-digit subgroups of division 77)
# Output, per country (prefix mys_ or idn_):
#         output/<prefix>sitc1_export_value.png / .pdf   (all sections)
#         output/<prefix>sitc1_export_share.png / .pdf
#         output/<prefix>sitc7_export_value.png / .pdf   (divisions of section 7)
#         output/<prefix>sitc77_export_value.png / .pdf  (4-digit subgroups of division 77)
#
# Run from the repository root:
#   Rscript scripts/export_section_lines.R
#
# Needs the R packages dplyr, readr, ggplot2 and scales.
# =============================================================================

library(dplyr)
library(readr)
library(ggplot2)


# ---- 1. Settings ------------------------------------------------------------

# One row per country: its name, its data file, and the start of its file names.
countries <- tribble(
  ~country,    ~input_file,             ~input_file_4digit,     ~output_stem,
  "Malaysia",  "data/export_mys2.csv",  "data/export_mys4.csv", "output/mys_",
  "Indonesia", "data/export_idn2.csv",  NA,                     "output/idn_",
  "Viet Nam",  "data/export_vnm2.csv",  "data/export_vnm4.csv", "output/vnm_"
)

names_file <- "data/sitc2_names.csv"

first_year <- 1964
last_year  <- 2024
charts     <- c("value", "share")   # which charts to draw (see below)
section    <- NA    # NA  = one panel per 1-digit section
                    # "7" = one panel per 2-digit division of section 7
                    # "77" = one panel per 4-digit subgroup of division 77
panel_digits <- NA  # digits of the codes in the panels; NA = 2 for a section,
                    # 4 for a division. 4 with a section ("7") = 4-digit
                    # subgroups of the whole section (needs the 4-digit file).
max_panels <- 25    # with more subgroups than this, keep the largest ...
top_n      <- 15    # ... top_n (by total value over the period) and add up
                    # the rest into one "Other" panel

# Chart types:
#   value      = export value, each panel with its own vertical scale
#   value_same = export value, the same vertical scale in every panel
#   share      = share of total exports
#   share_within = share of the chosen section's (or division's) own exports,
#                  so the panels add up to 100% each year (needs a section)
#
# Optional command-line arguments: first year, last year, which charts
# (comma-separated, e.g. "value,share"), which countries, a section to
# break into its divisions, and the digits of the panel codes, e.g.
#   Rscript scripts/export_section_lines.R 1966 1995 share
#   Rscript scripts/export_section_lines.R 1966 1990 value_same Malaysia
#   Rscript scripts/export_section_lines.R 1970 2024 value,share Malaysia 7
#   Rscript scripts/export_section_lines.R 1970 2024 value,share Malaysia 77
#   Rscript scripts/export_section_lines.R 1970 1990 value,share Malaysia 7 4
# For a period other than the default, the years are added to the file names
# (e.g. output/mys_sitc1_export_share_1966_1995.png).
args <- commandArgs(trailingOnly = TRUE)
file_suffix <- ""
if (length(args) >= 2) {
  first_year  <- as.integer(args[1])
  last_year   <- as.integer(args[2])
  file_suffix <- sprintf("_%d_%d", first_year, last_year)
}
if (length(args) >= 3) charts <- strsplit(args[3], ",")[[1]]
if (length(args) >= 4) {
  countries <- countries %>% filter(country %in% strsplit(args[4], ",")[[1]])
}
if (length(args) >= 5) section <- args[5]
if (length(args) >= 6) panel_digits <- as.integer(args[6])
if (is.na(panel_digits)) {
  panel_digits <- if (!is.na(section) && nchar(section) == 2) 4 else 2
}

value_colour   <- "#eb6834"   # orange: line in the export value chart
share_colour   <- "#2a78d6"   # blue: highlighted section in the share chart
context_colour <- "#d6d5d0"   # the other panels' lines, in the background
text_colour    <- "#52514e"


# ---- 2. Read one country's data: one row per panel (section or division) ----

sitc_names <- read_csv(names_file, col_types = cols(.default = col_character()))

# digits = 2 for a file of 2-digit divisions, 4 for a file of 4-digit subgroups.
read_panels <- function(input_file, digits) {
  exports <- read_csv(input_file,
                      col_types = cols(product_sitc_code = col_character())) %>%
    filter(year >= first_year, year <= last_year) %>%
    # The Atlas drops the leading zero of SITC codes ("5" is division 05,
    # "111" is subgroup 0111), so pad the codes back to their full length.
    # The section is the first digit ("05" -> "0").
    mutate(product = sprintf(paste0("%0", digits, "d"), as.integer(product_sitc_code)),
           section = substr(product, 1, 1))

  # Total exports of each year, over all products (for the shares).
  totals <- exports %>%
    group_by(year) %>%
    summarise(total = sum(export_value), .groups = "drop")

  if (is.na(section)) {
    # One panel per section: add up its divisions.
    panels <- exports %>% mutate(code = section)
  } else {
    # One panel per product code that starts with the chosen code
    # (divisions of section "7", or subgroups of division "77").
    panels <- exports %>%
      filter(startsWith(product, !!section)) %>%
      mutate(code = product)
  }

  # Too many codes for readable panels: keep the largest over the whole
  # period and add up the rest into one "Other" panel.
  n_codes <- n_distinct(panels$code)
  if (n_codes > max_panels) {
    largest <- panels %>%
      group_by(code) %>%
      summarise(period_total = sum(export_value), .groups = "drop") %>%
      slice_max(period_total, n = top_n, with_ties = FALSE) %>%
      pull(code)
    panels <- panels %>% mutate(code = if_else(code %in% largest, code, "Other"))
    other_name <- sprintf("Other %d subgroups combined", n_codes - top_n)
  } else {
    other_name <- NA
  }

  panels %>%
    group_by(year, code) %>%
    summarise(export_value = sum(export_value), .groups = "drop") %>%
    left_join(totals, by = "year") %>%
    mutate(share_pct = 100 * export_value / total) %>%
    # Share of the panels' own sum, i.e. of the chosen section or division
    # (all its codes are in the panels, "Other" included).
    group_by(year) %>%
    mutate(share_within_pct = 100 * export_value / sum(export_value)) %>%
    ungroup() %>%
    left_join(sitc_names, by = "code") %>%
    mutate(name = case_when(code == "Other" ~ other_name,
                            is.na(name)     ~ "(name not in data/sitc2_names.csv)",
                            TRUE            ~ name),
           # Panel title, e.g. "7  Machinery and transport equipment";
           # the "Other" panel comes last.
           panel = if_else(code == "Other", name, paste0(code, "  ", name)),
           panel = factor(panel, levels = unique(panel[order(code == "Other", code)])),
           value_bn = export_value / 1e9)
}

# Words used in titles and file names, depending on the panels.
if (is.na(section)) {
  panel_words <- "SITC section"
  intro       <- ""
  other_words <- "the other nine sections"
  file_level  <- "sitc1_"
} else if (panel_digits == 2) {
  section_name <- sitc_names$name[sitc_names$code == section]
  panel_words  <- "SITC division"
  intro        <- sprintf("Section %s, %s. ", section, section_name)
  other_words  <- sprintf("the other divisions of section %s", section)
  file_level   <- sprintf("sitc%s_", section)
} else if (nchar(section) == 2) {
  section_name <- sitc_names$name[sitc_names$code == section]
  panel_words  <- "SITC 4-digit subgroup"
  intro        <- sprintf("Division %s, %s. ", section, section_name)
  other_words  <- sprintf("the other subgroups of division %s", section)
  file_level   <- sprintf("sitc%s_", section)
} else {
  # 4-digit subgroups of a whole section (largest ones + "Other").
  section_name <- sitc_names$name[sitc_names$code == section]
  panel_words  <- "SITC 4-digit subgroup"
  intro        <- sprintf("Section %s, %s: the %d largest subgroups over the period. ",
                          section, section_name, top_n)
  other_words  <- "the other panels"
  file_level   <- sprintf("sitc%s_4digit_", section)
}

# Layout: 2 columns for up to 10 panels, 4 for up to 16, 5 for more
# (set for each chart in section 6, once the number of panels is known).
set_layout <- function(n_panels) {
  if (n_panels <= 10) {
    list(cols = 2, wrap = 50, width = 10, height = 8.5, xgap = 10)
  } else if (n_panels <= 16) {
    list(cols = 4, wrap = 32, width = 14, height = 10, xgap = 24)
  } else {
    list(cols = 5, wrap = 28, width = 15, height = 11, xgap = 10)
  }
}


# ---- 3. A shared look for all charts ----------------------------------------

base_chart_theme <- theme_minimal(base_size = 10) +
  theme(
    panel.grid.minor   = element_blank(),
    panel.grid.major.x = element_blank(),
    panel.grid.major.y = element_line(colour = "#ebeae6", linewidth = 0.3),
    strip.text         = element_text(hjust = 0, face = "bold", size = 8.5),
    axis.text          = element_text(colour = text_colour, size = 7.5),
    axis.title         = element_text(colour = text_colour, size = 8.5),
    plot.title         = element_text(face = "bold", size = 13),
    plot.subtitle      = element_text(colour = text_colour, size = 9.5),
    plot.caption       = element_text(colour = text_colour, size = 7.5, hjust = 0),
    plot.title.position   = "plot",
    plot.caption.position = "plot",
    panel.spacing      = unit(10, "pt"),
    plot.background    = element_rect(fill = "white", colour = NA)
  )

year_axis <- scale_x_continuous(breaks = scales::breaks_pretty(6),  # 10-year steps, or 5 for a short period
                                expand = expansion(mult = 0.02))

source_note <- paste0(
  "Source: Harvard Growth Lab, Atlas of Economic Complexity (SITC Rev. 2). ",
  "Values in current US$.")

save_chart <- function(plot, file_stem) {
  for (ext in c("png", "pdf")) {
    ggsave(paste0(file_stem, ".", ext), plot,
           width = chart_width, height = chart_height, dpi = 200, bg = "white")
  }
}


# ---- 4. Chart 1: export value, one panel per section ------------------------

# same_scale = FALSE: each panel has its own y-axis. Sections differ by two
#   orders of magnitude, and a shared axis flattens the small ones.
# same_scale = TRUE: one y-axis for all panels, so sizes compare directly;
#   the other nine sections are drawn in grey behind, as in the share chart.
value_chart <- function(sections, country, same_scale = FALSE) {
  background <- sections %>%
    rename(other_section = panel) %>%
    select(year, value_bn, other_section)

  ggplot(sections, aes(x = year, y = value_bn)) +
    { if (same_scale) geom_line(data = background,
                                aes(group = other_section),
                                colour = context_colour, linewidth = 0.35) } +
    geom_line(colour = value_colour, linewidth = 0.7) +
    facet_wrap(~ panel, ncol = panel_cols,
               scales = if (same_scale) "fixed" else "free_y",
               labeller = label_wrap_gen(width = wrap_width)) +
    year_axis +
    scale_y_continuous(labels = scales::label_comma(),  # decimals chosen per panel
                       limits = c(0, NA),
                       expand = expansion(mult = c(0, 0.08))) +
    labs(title    = sprintf("%s: exports by %s, %d-%d",
                            country, panel_words, data_from, data_to),
         subtitle = if (same_scale) {
           paste0(intro, "Export value, US$ billion. Same vertical scale in every panel. Grey lines: ",
                  other_words, ".")
         } else {
           paste0(intro, "Export value, US$ billion. Each panel has its own vertical scale.")
         },
         x = NULL, y = "US$ billion",
         caption = source_note) +
    chart_theme
}


# ---- 5. Chart 2: share of total exports, same scale in every panel ----------

# The grey lines are the other nine sections, so each panel shows where its
# section stands relative to the rest.
share_chart <- function(sections, country, within = FALSE) {
  # within = TRUE: share of the chosen section's (or division's) exports.
  if (within) {
    sections <- sections %>% mutate(share_pct = share_within_pct)
    group_words <- if (nchar(section) == 1) paste("section", section)
                   else paste("division", section)
  }
  background <- sections %>%
    rename(other_section = panel) %>%
    select(year, share_pct, other_section)

  ggplot(sections, aes(x = year, y = share_pct)) +
    geom_line(data = background,
              aes(group = other_section),
              colour = context_colour, linewidth = 0.35) +
    geom_line(colour = share_colour, linewidth = 0.8) +
    facet_wrap(~ panel, ncol = panel_cols,
               labeller = label_wrap_gen(width = wrap_width)) +
    year_axis +
    scale_y_continuous(labels = function(x) paste0(x, "%"),
                       limits = c(0, NA),
                       expand = expansion(mult = c(0, 0.05))) +
    labs(title    = if (within) {
                      sprintf("%s: share of %s exports by %s, %d-%d",
                              country, group_words, panel_words, data_from, data_to)
                    } else {
                      sprintf("%s: share of total exports by %s, %d-%d",
                              country, panel_words, data_from, data_to)
                    },
         subtitle = paste0(intro,
                           if (within) {
                             paste0("Share of ", group_words, " exports in each year ",
                                    "(the panels add up to 100%). Grey lines: ")
                           } else {
                             "Share of total goods exports in each year. Grey lines: "
                           },
                           other_words, "."),
         x = NULL,
         y = if (within) paste("Share of", group_words, "exports") else "Share of total exports",
         caption = source_note) +
    chart_theme
}


# ---- 6. Draw and save the charts for every country --------------------------

for (i in seq_len(nrow(countries))) {
  country  <- countries$country[i]
  stem     <- paste0(countries$output_stem[i], file_level)
  if (panel_digits == 4) {
    # 4-digit subgroups come from the 4-digit file.
    if (is.na(countries$input_file_4digit[i])) {
      cat(country, ": no 4-digit data file, skipped\n", sep = "")
      next
    }
    sections <- read_panels(countries$input_file_4digit[i], digits = 4)
  } else {
    sections <- read_panels(countries$input_file[i], digits = 2)
  }

  layout       <- set_layout(n_distinct(sections$panel))
  panel_cols   <- layout$cols
  wrap_width   <- layout$wrap
  chart_width  <- layout$width
  chart_height <- layout$height
  # Wider gaps between columns keep the end years of neighbouring panels apart.
  chart_theme  <- base_chart_theme + theme(panel.spacing.x = unit(layout$xgap, "pt"))

  # Years actually in the data (the file may start later than first_year).
  # Titles and file names show these, not the years asked for.
  data_from <- min(sections$year)
  data_to   <- max(sections$year)
  if (file_suffix != "") file_suffix <- sprintf("_%d_%d", data_from, data_to)
  if (data_from > first_year || data_to < last_year) {
    cat(country, ": data cover ", data_from, "-", data_to, " only\n", sep = "")
  }

  if ("value" %in% charts) {
    file_stem <- paste0(stem, "export_value", file_suffix)
    save_chart(value_chart(sections, country), file_stem)
    cat(country, ": wrote ", file_stem, " (.png and .pdf)\n", sep = "")
  }
  if ("value_same" %in% charts) {
    file_stem <- paste0(stem, "export_value_same_scale", file_suffix)
    save_chart(value_chart(sections, country, same_scale = TRUE), file_stem)
    cat(country, ": wrote ", file_stem, " (.png and .pdf)\n", sep = "")
  }
  if ("share" %in% charts) {
    file_stem <- paste0(stem, "export_share", file_suffix)
    save_chart(share_chart(sections, country), file_stem)
    cat(country, ": wrote ", file_stem, " (.png and .pdf)\n", sep = "")
  }
  if ("share_within" %in% charts) {
    if (is.na(section)) {
      cat(country, ": share_within needs a section or division, skipped\n", sep = "")
    } else {
      level <- if (nchar(section) == 1) "section" else "division"
      file_stem <- paste0(stem, "export_share_of_", level, file_suffix)
      save_chart(share_chart(sections, country, within = TRUE), file_stem)
      cat(country, ": wrote ", file_stem, " (.png and .pdf)\n", sep = "")
    }
  }
}
