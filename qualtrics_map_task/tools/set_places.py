#!/usr/bin/env python3
"""
set_places.py: set the city/town labels of a map file (maps/<id>.js) from the Simplemaps UK cities CSV.

Download the free "Basic" UK cities database from https://simplemaps.com/data/uk-cities
(licence: CC BY 4.0, attribution required; the credit is written into the map file and shown under the map).

Usage:
  python3 tools/set_places.py ukcities.csv maps/wm.js "Birmingham,Wolverhampton:l,Coventry,..."

Each item in the list is one label:
  Name                 look up Name in the CSV (if several places share the name, the biggest is used)
  Label=CSVName        show "Label" but look up "CSVName" (e.g. Cardiff=Caerdydd: the CSV uses Welsh names)
  Name@lon@lat         give the position yourself (e.g. places outside the UK, such as Dublin)
  ...:l                put the label to the left of the dot (useful near the right-hand edge)

This is how the shipped maps were made:
  python3 tools/set_places.py ukcities.csv maps/uk.js "London,Birmingham,Manchester,Newcastle,Glasgow,Cardiff=Caerdydd,Belfast,Dublin@-6.2603@53.3498"
  python3 tools/set_places.py ukcities.csv maps/wm.js "Birmingham,Wolverhampton:l,Coventry,Stoke-on-Trent,Stafford,Telford,Shrewsbury:l,Hereford,Worcester"
"""
import csv, json, re, sys

CREDIT = "City locations: simplemaps.com (CC BY 4.0)"


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    csv_path, js_path, spec = sys.argv[1:]
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
    by_name = {}
    for r in rows:
        for key in {r["city"].strip().lower(), r["city_ascii"].strip().lower()}:
            by_name.setdefault(key, []).append(r)

    places = []
    for item in [s.strip() for s in spec.split(",") if s.strip()]:
        side = None
        if item.endswith(":l"):
            item, side = item[:-2], "l"
        if "@" in item:
            label, lon, lat = item.split("@")
            p = {"name": label.strip(), "lon": round(float(lon), 4), "lat": round(float(lat), 4), "src": "manual"}
        else:
            label, _, look = item.partition("=")
            look = (look or label).strip()
            hits = by_name.get(look.lower())
            if not hits:
                sys.exit(f"'{look}' is not in the CSV. Try its Welsh/Gaelic name (Label=CSVName) or give Name@lon@lat.")
            best = max(hits, key=lambda r: float(r["population"] or 0))
            if len(hits) > 1:
                print(f"  note: {len(hits)} places called '{look}'; using the one in {best['admin_name']} (largest)")
            p = {"name": label.strip(), "lon": round(float(best["lng"]), 4), "lat": round(float(best["lat"]), 4)}
        if side:
            p["side"] = side
        places.append(p)
        print(f"  {p['name']:<16} {p['lon']:>9.4f} {p['lat']:>8.4f}" + ("   (given by hand)" if p.get("src") else ""))

    js = open(js_path, encoding="utf-8").read()
    m = re.search(r'window\.PD_MAPS\[("[^"]+")\] = (\{.*\});\s*$', js, re.S)
    if not m:
        sys.exit("That does not look like a map file from the maps/ folder.")
    data = json.loads(m.group(2))
    data["places"] = places
    data["placesCredit"] = CREDIT
    header = js[: m.start()]
    if "simplemaps" not in header:
        header = header.replace("window.PD_MAPS = window.PD_MAPS", f"/* {CREDIT}: https://simplemaps.com/data/uk-cities */\nwindow.PD_MAPS = window.PD_MAPS", 1)
    out = header + f"window.PD_MAPS[{m.group(1)}] = " + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n"
    open(js_path, "w", encoding="utf-8").write(out)
    print("updated", js_path)


if __name__ == "__main__":
    main()
