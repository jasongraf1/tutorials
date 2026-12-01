# decode_pd_map.R
# Turns the map data saved by the Qualtrics map task into one row per drawing.
#
# Usage:
#   source("decode_pd_map.R")
#   raw   <- readr::read_csv("my_qualtrics_export.csv", show_col_types = FALSE)
#   raw   <- raw[-(1:2), ]                      # Qualtrics adds two extra header rows
#   maps  <- decode_pd_column(raw, id_col = "ResponseId", map_col = "MapTask")
#   maps                                        # one row per drawing, with an sf geometry column
#   plot(sf::st_geometry(maps))
#
# Coordinates are WGS84 longitude/latitude (EPSG:4326). They are rounded to 0.01 degrees (about 1 km) on the UK map
# and 0.001 degrees (about 110 m) on the West Midlands map.
# Packages: jsonlite, sf, dplyr, purrr

library(jsonlite)
library(sf)
library(dplyr)
library(purrr)

decode_pd_map <- function(json) {
  if (is.na(json) || !startsWith(trimws(json), "{")) return(NULL)   # e.g. "MAP_NOT_LOADED" or empty
  o <- fromJSON(json, simplifyVector = FALSE)
  if (length(o$d) == 0) return(NULL)
  map_dfr(seq_along(o$d), function(i) {
    x <- o$d[[i]]
    p <- unlist(x$p)
    u <- if (is.null(o$u)) 100 else o$u        # stored units per degree: 100 (UK map) or 1000 (West Midlands map)
    m <- cbind(cumsum(p[c(TRUE, FALSE)]), cumsum(p[c(FALSE, TRUE)])) / u     # undo the delta coding
    geom <- if (x$s == "a" && nrow(m) >= 3) st_polygon(list(rbind(m, m[1, ]))) else st_linestring(m)
    tibble(
      n = i,
      label = x$l,
      comment = x$c,
      shape = if (identical(class(geom)[2], "POLYGON")) "area" else "line",
      draw_ms = x$ms,
      pointer = x$pt,                 # m = mouse, t = touch, p = pen
      map = if (is.null(o$m)) "uk" else o$m,   # which map the participant used ("uk" or "wm")
      places_shown = o$pl == 1,
      map_w_px = o$w, map_h_px = o$h,
      task_ms = o$ms,
      app_version = o$v,
      geometry = st_sfc(geom, crs = 4326)
    )
  })
}

decode_pd_column <- function(df, id_col = "ResponseId", map_col = "MapTask") {
  df |>
    select(all_of(c(id_col, map_col))) |>
    mutate(drawings = map(.data[[map_col]], decode_pd_map)) |>
    filter(!map_lgl(drawings, is.null)) |>
    select(all_of(id_col), drawings) |>
    tidyr::unnest(drawings) |>
    st_as_sf(crs = 4326)
}
