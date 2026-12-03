# Perceptual map task for Qualtrics

Participants draw areas or lines on a map of the UK and Ireland and name each one. Students add it to a
Qualtrics survey by pasting one code snippet into one question.

## Files

| File | Purpose |
|---|---|
| `builder.html` | **Start here.** Students choose wording and options, copy the snippet, and follow the how-to steps. |
| `map.html` | The map task itself. It runs inside an iframe in the survey. Open it directly for a practice run (add `?map=wm` for the West Midlands). |
| `maps/uk.js`, `maps/wm.js` | One file per map: outline, bounds, city labels and how finely drawings are stored. `map.html` loads the one it is asked for. Keep this folder next to `map.html`. |
| `custom_maps_help.html` | How to add a map of another area from a GeoJSON file, with an in-browser checker that writes the `make_region_map.py` command. Linked from the builder. |
| `results.html` | **Results viewer.** Upload the Qualtrics CSV and get one image per participant (zip), a combined overlay or density image, and a CSV of the drawings. Runs entirely in the browser. |
| `example_export.csv` | Synthetic Qualtrics-style export (12 made-up participants, West Midlands) for trying the results viewer. Not real data. |
| `decode_pd_map.R` | Turns the saved data into one row per drawing with an `sf` geometry (WGS84 lon/lat). |
| `tools/set_places.py` | Sets a map's city and town labels from the Simplemaps UK cities CSV (instructions in its header). |
| `tools/make_region_map.py` | Builds a new regional map file (like `maps/wm.js`) from open boundary data. Only needed if you want another region. |

Put the folder at `qualtrics_map_task/` in the `tutorials` repo. `map.html` expects `../cat-favicon.png`.
After GitHub Pages deploys, `builder.html` is at
`https://jasongraf1.github.io/tutorials/qualtrics_map_task/builder.html`.
When opened from the web it fills in the correct `map.html` address itself.

## Maps

| Map | `map=` | Detail | Stored precision |
|---|---|---|---|
| UK and Ireland (Shetland left out; Orkney kept) | `uk` | Coastline, 8 cities | 0.01° (about 1 km) |
| West Midlands region | `wm` | Region outline, neighbouring counties in grey, optional county and borough boundaries (14 units), 9 towns and cities | 0.001° (about 110 m) |

The builder's "Which map?" choice sets `map=`; for the West Midlands it also offers `borders=1/0`. Boundaries can
influence where people draw, so consider switching them off for a more spontaneous task.

**Sources.** UK outline: Natural Earth 1:50m countries. West Midlands: Natural Earth 1:10m admin-1 (county and
borough level), clipped and simplified. Both are public domain. City and town positions come from the free Basic
UK cities database from [Simplemaps](https://simplemaps.com/data/uk-cities), licensed CC BY 4.0, which requires
attribution. The credit is written into each map file and shown under the map (when city names are on), on the
builder and results pages, and on the results images. Dublin is not in the UK dataset, so its position was entered
by hand (-6.2603, 53.3498). The CSV itself is not in the repo; download it from Simplemaps to re-run `tools/set_places.py`.

**Adding a map.** The base map is loaded by the page and never saved in Qualtrics, so its size has no effect on
the stored data. A bigger map file only means a slower page load. What goes into Qualtrics is the participant's
drawings: the number of points (simplified automatically) times the stored precision. To add another region, run
`tools/make_region_map.py` (see `custom_maps_help.html`), then add one entry to `DEFAULTS.maps` in `builder.html`.
The builder's "Which map?" list is built from `DEFAULTS.maps`, so no other edit is needed.

## How it works

1. The student's Text Entry (essay box) question gets the snippet. The snippet hides the text box, adds an iframe
   pointing at `map.html`, and hides Qualtrics' Next button.
2. Every time the participant saves, edits or deletes a drawing, `map.html` sends the full set of drawings to the
   survey with `postMessage`. The snippet writes it into the hidden text box, so it is stored as an ordinary
   response. There is no Embedded Data and no Survey Flow step.
3. The Next button appears once the participant has at least `min` named drawings and no naming box open.
4. If the participant presses Back, the survey sends the saved text back to the map, which redraws it.
5. If the map has not loaded after 15 seconds, the box is set to `MAP_NOT_LOADED` and Next is shown, so nobody is stuck.

**Settings** travel in the iframe address (`task`, `label`, `comment`, `min`, `places`, `req`, `max`).
**Security:** the map only sends data to the origin named in `parent=` (the survey's own address). The survey only
accepts messages from the iframe it created, from the map's origin.

## Data format

One JSON string per participant, for example:

```
{"v":"pdq 0.2","m":"uk","u":100,"pl":1,"w":364,"h":475,"ms":3455,"n":1,
 "d":[{"l":"Brummie","c":"comment","s":"a","ms":2100,"pt":"m","p":[-530,5394,12,-3,...]}]}
```

`v` app version, `pl` cities shown, `w`/`h` displayed map size in px, `ms` time on task, `n` number of drawings.
Each drawing: `l` name, `c` comment, `s` shape (`a` area, `l` line), `ms` drawing time, `pt` pointer (m/t/p),
`p` points as whole units of 1/`u` degree (first point absolute, then changes from point to point). `m` is the map
used (`uk` or `wm`) and `u` its precision (100 or 1000), so the R script knows how to decode it.
Strokes are simplified (Douglas-Peucker) and rounded. The data is shrunk further
automatically if it would exceed the character budget (`max`, default 10 000).

## What simplified or limits

- Freehand drawing is not keyboard-operable. Set the minimum to 0 for people who cannot draw, and consider
  offering an alternative question.
- No pinch-zoom or pan (kept out of version 1 for simplicity).
- Qualtrics' limits on stored text have changed before (community reports of truncation at about 15 KB, and of
  failures above about 1,000 characters in the newer survey-taking experience). Test with a real response.

## Results viewer (`results.html`)

Upload the CSV from Qualtrics (Data & Analysis, Export & Import, Export Data, CSV). The page finds the map column
itself and:
- skips survey previews, and lists responses where the map did not load, were empty or were unreadable;
- names participants P001, P002… (safest if images will be shared) or by any column, such as `ResponseId`;
- **All drawings together:** an *overlay* (every area see-through, darker where more people overlap) or a *density* map
  (how many participants included each place in an area they drew; each participant counts once per place).
  You can restrict either to one name, for example only "Brummie". Names are matched ignoring capitals and
  punctuation, but spelling variants ("Brum", "Brummy") count separately, so code them yourself for serious analysis;
- **One image per participant:** map, numbered drawings, names and (optionally) comments, downloaded as one zip of PNGs;
- **Drawings as data:** a CSV with one row per drawing and the outline as WKT (longitude, latitude).

The file is read in the browser and nothing is uploaded. Images may contain comments, so store them as your
ethics approval requires. The density and overlay images use areas only, plus lines in the overlay if ticked.
Images are 1000 px wide; change `IMG_WIDTH` at the top of the script for larger ones.

## Trial-run checklist (before real participants)

- [ ] Ask your Qualtrics administrator that custom JavaScript and embedded pages are allowed on your account.
- [ ] Paste the snippet into a Text Entry (essay) question. In Preview, the map appears and the text box is hidden.
- [ ] Next is hidden until you save a drawing, hidden again while the naming box is open, and shown after saving.
- [ ] Try each map you plan to use (UK and West Midlands). Check city labels are sensible and the boundaries option does what you expect.
- [ ] Draw an area and a line. Check both get numbered badges and appear in "Your drawings".
- [ ] Press Back then forward: your drawings are still there.
- [ ] Complete the **anonymous link** on a phone (iPhone Safari and Android Chrome). Drawing works, and the page still scrolls when you swipe outside the map.
- [ ] In Data & Analysis, the question column holds text starting `{"v":"pdq`. Draw a very detailed shape and confirm the stored text is not cut off.
- [ ] Export the CSV and run `decode_pd_map.R`. Plot the drawings and check they land where you drew them.
- [ ] Upload that export to `results.html`: check participants, the combined image and the zip look right.
- [ ] Delete test responses.
- [ ] Ethics and data-protection sign-off is handled on the Qualtrics side. Drawings and comments are free text, so mention that in your information sheet.

## Tested here, and not

Tested with a stand-in "Qualtrics" page on a different origin, in desktop Chrome with a mouse: snippet generation
for both maps, drawings landing at the right longitude and latitude on both maps (checked by decoding the saved data),
message passing, saving, restoring after reload, undo, Next show/hide, `MAP_NOT_LOADED` fallback, wrong-question-type
warning, data size under a stress scribble, and the layout at 390 px and 1100 px wide.

The results viewer was tested in desktop Chrome with the synthetic example and a deliberately messy export (preview and
unfinished rows, failed loads, an empty response, mixed maps, an unknown map, quotes, line breaks and emoji in comments):
the zip opens and passes a CRC check, images decode, overlapping areas are darker in both styles, and the WKT parses.

**Not tested:** a real Qualtrics export (the layout above follows Qualtrics' usual three header rows, but check yours),
very large files (hundreds of participants), real Qualtrics (its page structure, the Add JavaScript panel, how it stores long text), touch screens
and iOS Safari, and `decode_pd_map.R` (no R available where this was built).
