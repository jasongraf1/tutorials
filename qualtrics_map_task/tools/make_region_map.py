#!/usr/bin/env python3
"""
make_region_map.py: build a regional map file (maps/<id>.js) for the Qualtrics map task.

It reads a GeoJSON file of administrative units (written for Natural Earth's
ne_10m_admin_1_states_provinces.geojson, which is public domain), picks the units that make up your
region, adds the neighbouring units as grey context, clips everything to a bounding box,
simplifies it, and writes a small JavaScript file that map.html can load.

Example (this is how maps/wm.js was made):

  python3 tools/make_region_map.py ne_10m_admin_1_states_provinces.geojson \
      --id wm --name "West Midlands" \
      --inside "Shropshire,Herefordshire,Stoke-on-Trent,Telford and Wrekin,Staffordshire,Worcestershire,Warwickshire,Solihull,Coventry,Birmingham,Sandwell,Dudley,Walsall,Wolverhampton" \
      --bbox -3.40 51.75 -0.95 53.25 --tol 0.001 \
      --places "Birmingham:-1.90:52.48,Wolverhampton:-2.13:52.59:l" \
      --out maps/wm.js

Needs: pip install shapely
Always check the result by eye (open map.html?map=<id>).
Then set the city/town labels from the Simplemaps CSV with tools/set_places.py (positions typed into --places are
only a fallback; set_places.py replaces them).
"""
import argparse, json, sys
from shapely.geometry import shape, box, mapping
from shapely.ops import unary_union


def rings_of(geom, nd):
    """Polygon/MultiPolygon -> list of rings ([[lon, lat], ...])."""
    polys = [geom] if geom.geom_type == "Polygon" else [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon"]
    out = []
    for p in polys:
        for r in [p.exterior, *p.interiors]:
            pts = [[round(x, nd), round(y, nd)] for x, y in r.coords]
            if len(pts) >= 4:
                out.append(pts)
    return out


def lines_of(geom, nd):
    """Line geometries -> list of lines."""
    parts = [geom] if geom.geom_type == "LineString" else [g for g in getattr(geom, "geoms", []) if g.geom_type == "LineString"]
    return [[[round(x, nd), round(y, nd)] for x, y in l.coords] for l in parts if len(l.coords) >= 2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("geojson")
    ap.add_argument("--id", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--inside", required=True, help="comma-separated unit names that make up the region")
    ap.add_argument("--name-field", default="name")
    ap.add_argument("--country-field", default="admin")
    ap.add_argument("--country", default="United Kingdom", help="only use units from this country (blank = all)")
    ap.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("W", "S", "E", "N"))
    ap.add_argument("--tol", type=float, default=0.001, help="simplification tolerance in degrees")
    ap.add_argument("--decimals", type=int, default=3)
    ap.add_argument("--places", default="", help="Name:lon:lat[:l],Name:lon:lat[:l]  (add :l to put the label left of the dot)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    W, S, E, N = a.bbox
    clip = box(W, S, E, N)
    inside_names = [s.strip() for s in a.inside.split(",")]
    data = json.load(open(a.geojson, encoding="utf8"))
    inside, context, seen = [], [], set()
    for f in data["features"]:
        p = f["properties"]
        if a.country and p.get(a.country_field) != a.country:
            continue
        g = shape(f["geometry"])
        if not g.is_valid:
            g = g.buffer(0)
        if not g.intersects(clip):
            continue
        g = g.intersection(clip)
        if g.is_empty:
            continue
        nm = p.get(a.name_field)
        if nm in inside_names and nm not in seen:
            inside.append(g); seen.add(nm)
        elif nm not in inside_names:
            context.append(g)
    missing = [n for n in inside_names if n not in seen]
    if missing:
        sys.exit("Could not find these units: " + ", ".join(missing))

    region = unary_union(inside)
    ctx = unary_union(context).difference(region)
    # borders: all unit boundaries, shared edges once
    borders = unary_union([g.boundary for g in inside + context]).intersection(clip.buffer(-1e-9))
    nd = a.decimals
    simp = lambda g: g.simplify(a.tol, preserve_topology=True)

    places = []
    for item in filter(None, a.places.split(",")):
        bits = item.split(":")            # Name:lon:lat or Name:lon:lat:l  (l = write the label to the left of the dot)
        place = {"name": bits[0].strip(), "lon": float(bits[1]), "lat": float(bits[2])}
        if len(bits) > 3 and bits[3].strip() == "l":
            place["side"] = "l"
        places.append(place)

    layers = [
        {"name": "context", "fill": "#ebe8df", "stroke": "none", "rings": rings_of(simp(ctx), nd)},
        {"name": "region", "fill": "#fbfaf6", "stroke": "none", "rings": rings_of(simp(region), nd)},
        {"name": "borders", "show": "borders", "fill": "none", "stroke": "#b3b8bd", "sw": 0.8, "lines": lines_of(simp(borders), nd)},
        {"name": "outline", "fill": "none", "stroke": "#6b7580", "sw": 1.8, "lines": lines_of(simp(region.boundary.intersection(clip.buffer(-1e-9))), nd)},
    ]
    m = {
        "id": a.id, "name": a.name,
        "bounds": {"west": W, "east": E, "south": S, "north": N},
        "centreLat": round((S + N) / 2, 2),
        "prec": 1000,                # stored coordinates: whole thousandths of a degree (about 110 m)
        "eps": a.tol * 3,            # starting simplification for drawings, in degrees
        "background": "#ebe8df",
        "places": places,
        "layers": layers,
    }
    js = "/* Map data for the Qualtrics map task: %s. Generated by tools/make_region_map.py.\n" % a.name
    js += "   Source: Natural Earth 1:10m admin-1 (public domain), clipped and simplified. */\n"
    js += "window.PD_MAPS = window.PD_MAPS || {};\nwindow.PD_MAPS[%s] = %s;\n" % (json.dumps(a.id), json.dumps(m, separators=(",", ":"), ensure_ascii=False))
    open(a.out, "w", encoding="utf8").write(js)
    print("wrote", a.out, len(js) // 1024, "KB;", sum(len(l.get("rings", l.get("lines", []))) for l in layers), "parts")


if __name__ == "__main__":
    main()
