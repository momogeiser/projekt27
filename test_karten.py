import json
import sqlite3
import warnings
import webbrowser
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
import folium
from branca.element import MacroElement
from jinja2 import Template

warnings.filterwarnings("ignore", message="Measured")

# ---------------- Pfade und Einstellungen ----------------
ORDNER = r"C:\Users\momog\OneDrive\Desktop\Python\projekt27"

GRENZEN = ORDNER + r"\Karten"
LAYER = "swissBOUNDARIES3D_1_5_TLM_HOHEITSGEBIET"

SEEN_DATEI = ORDNER + r"\Karten\swissTLMRegio_Product_LV95.gpkg"   # swissTLM-Regio-Datei mit Gewässern
SEEN_LAYER = "tlmregio_hydrography_lake"

DB_DATEI = ORDNER + r"\project27.db"

MAX_GEMEINDEN = 2110   # Gesamtzahl für die Prozentangabe
MIN_PUNKTE = 3         # mind. so viele Track-Punkte in einer Gemeinde (filtert GPS-Ausreisser)
MIN_SEE_KM2 = 0.3      # kleinere Seen weglassen (0 = alle)
TRACK_ZEICHNEN = False # True: Track als rote Linie einblenden (nicht nach Jahr gefiltert)
# ----------------------------------------------------------

# 1) Track aus SQLite laden
con = sqlite3.connect(DB_DATEI)
track = pd.read_sql_query(
    "SELECT position_lat, position_long, timestamp FROM records "
    "WHERE position_lat IS NOT NULL AND position_long IS NOT NULL AND timestamp IS NOT NULL",
    con,
)
con.close()

# FIT-Dateien speichern Koordinaten oft als "Semicircles" statt Grad
if track["position_lat"].abs().max() > 180 or track["position_long"].abs().max() > 180:
    faktor = 180 / 2**31
    track["position_lat"] = track["position_lat"] * faktor
    track["position_long"] = track["position_long"] * faktor
    print("Koordinaten von Semicircles in Grad umgerechnet")

# Zeitstempel in Datum umwandeln (Text, Unix-Sekunden/-Millisekunden oder FIT-Sekunden)
ts = track["timestamp"]
if pd.api.types.is_numeric_dtype(ts):
    if ts.max() > 1e11:
        datum = pd.to_datetime(ts, unit="ms", utc=True)
    elif ts.max() < 1.3e9:   # FIT-Epoche (Sekunden seit 31.12.1989)
        datum = pd.to_datetime(ts + 631065600, unit="s", utc=True)
    else:
        datum = pd.to_datetime(ts, unit="s", utc=True)
else:
    datum = pd.to_datetime(ts, errors="coerce", utc=True)
track["jahr"] = datum.dt.year

# Ungültige Punkte entfernen
track = track[
    track["position_lat"].between(-90, 90)
    & track["position_long"].between(-180, 180)
    & track["jahr"].notna()
    & ((track["position_lat"] != 0) | (track["position_long"] != 0))
].reset_index(drop=True)
track["jahr"] = track["jahr"].astype(int)

JAHR_MIN, JAHR_MAX = int(track["jahr"].min()), int(track["jahr"].max())
print(f"{len(track)} Track-Punkte geladen, Jahre {JAHR_MIN} bis {JAHR_MAX} "
      f"(erster Zeitstempel: {datum.min()}, letzter: {datum.max()})")

# 2) Gemeinden und Schweizer Seeflächen laden
df = gpd.read_file(GRENZEN, layer=LAYER)
df.columns = [c.lower() if c != "geometry" else c for c in df.columns]
df = df[(df["icc"] == "CH") & (df["objektart"].isin(["Gemeindegebiet", "Kantonsgebiet"]))]
df["geometry"] = shapely.force_2d(df.geometry)
df = df.to_crs("EPSG:2056").reset_index(drop=True)

gemeinden_exakt = df[df["objektart"] == "Gemeindegebiet"][["bfs_nummer", "name", "geometry"]].copy()
umriss = gpd.GeoDataFrame(geometry=[df.geometry.make_valid().union_all()], crs="EPSG:2056")

# 3) Befahrene Gemeinden bestimmen (gesamt und pro Jahr)
punkte = gpd.GeoDataFrame(
    {"jahr": track["jahr"].to_numpy()},
    geometry=gpd.points_from_xy(track["position_long"], track["position_lat"]),
    crs="EPSG:4326",
).to_crs("EPSG:2056")

zuordnung = gpd.sjoin(punkte, gemeinden_exakt, how="inner", predicate="within")

gesamt = zuordnung.groupby("bfs_nummer").size()
bfs_liste = gesamt[gesamt >= MIN_PUNKTE].index.tolist()
anzahl = len(bfs_liste)
print(f"{anzahl} von {MAX_GEMEINDEN} Gemeinden befahren ({anzahl / MAX_GEMEINDEN * 100:.1f} %)")

# Punkte pro Gemeinde und Jahr für den Schieberegler in der Karte
bfs_jahre = {}
for (bfs, jahr), n in zuordnung.groupby(["bfs_nummer", "jahr"]).size().items():
    bfs_jahre.setdefault(int(bfs), {})[int(jahr)] = int(n)

# 4) Gemeinden und Kantonsgebiet-Seen gemeinsam vereinfachen
df["geometry"] = shapely.coverage_simplify(df.geometry.make_valid().to_numpy(), tolerance=50)
df = df.to_crs("EPSG:4326")

gemeinden = df[df["objektart"] == "Gemeindegebiet"].copy()
kantonsseen = df[df["objektart"] == "Kantonsgebiet"][["geometry"]]

felder = [c for c in ["name", "bfs_nummer", "einwohnerz", "kantonsnum"] if c in gemeinden.columns]
aliase = {"name": "Name:", "bfs_nummer": "BFS-Nr.:",
          "einwohnerz": "Einwohner:", "kantonsnum": "Kanton-Nr.:"}
gemeinden = gemeinden[felder + ["geometry"]]

# 5) Seen laden, zuschneiden, verschmelzen
seen = gpd.read_file(SEEN_DATEI, layer=SEEN_LAYER)
seen["geometry"] = shapely.force_2d(seen.geometry)
seen = seen.to_crs("EPSG:2056")
seen["geometry"] = seen.geometry.make_valid()
seen = gpd.clip(seen, umriss)
seen = seen[seen.geometry.area / 1e6 >= MIN_SEE_KM2]
seen["geometry"] = seen.geometry.simplify(30, preserve_topology=True)
seen = seen.to_crs("EPSG:4326")[["geometry"]]
seen = pd.concat([seen, kantonsseen], ignore_index=True).dissolve()

# 6) Karte
karte = folium.Map(
    location=[46.8, 8.2], zoom_start=8, tiles=None,
    scroll_wheel_zoom=True, zoom_snap=0.1, zoom_delta=0.25,
    wheel_px_per_zoom_level=240, max_zoom=20,
)

def stil(feature):
    if feature["properties"]["bfs_nummer"] in bfs_liste:
        return {"fillColor": "green", "fillOpacity": 1, "color": "black", "weight": 0.4}
    return {"fillColor": "white", "fillOpacity": 0, "color": "black", "weight": 0.3}

def hover(feature):
    return {"fillColor": "yellow", "fillOpacity": 0.6, "color": "black", "weight": 1.5}

gj = folium.GeoJson(
    gemeinden,
    style_function=stil,
    highlight_function=hover,
    tooltip=folium.GeoJsonTooltip(fields=felder, aliases=[aliase[f] for f in felder], sticky=True),
)
gj.add_to(karte)

folium.GeoJson(
    seen,
    style_function=lambda f: {"fillColor": "#9ecae1", "fillOpacity": 1, "color": "#9ecae1", "weight": 0},
    interactive=False,
).add_to(karte)

if TRACK_ZEICHNEN:
    t = track.iloc[::5].reset_index(drop=True)
    xy = gpd.GeoSeries(gpd.points_from_xy(t["position_long"], t["position_lat"]),
                       crs="EPSG:4326").to_crs("EPSG:2056")
    abstand = np.hypot(xy.x.diff(), xy.y.diff()).fillna(0)
    segment = (abstand > 500).cumsum()
    for _, teil in t.groupby(segment):
        if len(teil) > 1:
            folium.PolyLine(list(zip(teil["position_lat"], teil["position_long"])),
                            color="red", weight=2, opacity=0.9, interactive=False).add_to(karte)

# 7) Jahresfilter: Doppelregler + Statistik direkt in der Karte
HTML = """
<style>
#jahr-box{position:fixed;bottom:25px;left:50%;transform:translateX(-50%);z-index:9999;
  background:rgba(255,255,255,.95);padding:10px 22px 12px;border-radius:8px;
  box-shadow:0 1px 6px rgba(0,0,0,.35);font-family:sans-serif;font-size:14px;width:380px;text-align:center}
#jahr-box .dual{position:relative;height:26px;margin:8px 0}
#jahr-box .bar{position:absolute;top:11px;height:4px;left:0;right:0;background:#ccc;border-radius:2px}
#jahr-box .fill{position:absolute;top:11px;height:4px;background:green;border-radius:2px}
#jahr-box input[type=range]{position:absolute;left:0;top:0;width:100%;height:26px;margin:0;
  background:none;pointer-events:none;-webkit-appearance:none;appearance:none}
#jahr-box input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;pointer-events:auto;
  width:18px;height:18px;border-radius:50%;background:#fff;border:2px solid green;cursor:pointer}
#jahr-box input[type=range]::-moz-range-thumb{pointer-events:auto;
  width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid green;cursor:pointer}
</style>
<div id="jahr-box">
  <div id="jahr-text" style="font-weight:bold"></div>
  <div class="dual">
    <div class="bar"></div><div class="fill" id="j-fill"></div>
    <input type="range" id="j-start" step="1">
    <input type="range" id="j-stop" step="1">
  </div>
  <div id="jahr-stat"></div>
</div>
"""

JS = """
(function() {
  var layer = __LAYER__;
  var daten = __DATEN__;
  var minPunkte = __MINP__, maxGem = __MAXG__, jMin = __JMIN__, jMax = __JMAX__;
  var s1 = document.getElementById('j-start'), s2 = document.getElementById('j-stop');
  var fill = document.getElementById('j-fill');
  var box = document.getElementById('jahr-box');
  L.DomEvent.disableClickPropagation(box);
  L.DomEvent.disableScrollPropagation(box);

  [s1, s2].forEach(function(s) { s.min = jMin; s.max = jMax; });
  s1.value = jMin; s2.value = jMax;

  function besucht(bfs, a, b) {
    var d = daten[bfs];
    if (!d) return false;
    var n = 0;
    for (var j in d) {
      var y = parseInt(j);
      if (y >= a && y <= b) n += d[j];
    }
    return n >= minPunkte;
  }

  function stil(feature) {
    var a = parseInt(s1.value), b = parseInt(s2.value);
    if (besucht(feature.properties.bfs_nummer, a, b)) {
      return {fillColor: 'green', fillOpacity: 1, color: 'black', weight: 0.4};
    }
    return {fillColor: 'white', fillOpacity: 0, color: 'black', weight: 0.3};
  }

  function update(quelle) {
    var a = parseInt(s1.value), b = parseInt(s2.value);
    if (a > b) {
      if (quelle === 1) { s1.value = b; a = b; } else { s2.value = a; b = a; }
    }
    var spanne = Math.max(jMax - jMin, 1);
    fill.style.left = ((a - jMin) / spanne * 100) + '%';
    fill.style.right = ((jMax - b) / spanne * 100) + '%';
    document.getElementById('jahr-text').textContent = (a === b) ? a : (a + ' bis ' + b);

    layer.options.style = stil;   // damit der Hover danach den richtigen Stil wiederherstellt
    layer.setStyle(stil);

    var n = 0;
    for (var bfs in daten) { if (besucht(bfs, a, b)) n++; }
    document.getElementById('jahr-stat').textContent =
      n + ' von ' + maxGem + ' Gemeinden (' + (n / maxGem * 100).toFixed(1) + ' %)';
  }

  s1.addEventListener('input', function() { update(1); });
  s2.addEventListener('input', function() { update(2); });
  update(0);
})();
"""

JS = (JS.replace("__LAYER__", gj.get_name())
        .replace("__DATEN__", json.dumps(bfs_jahre))
        .replace("__MINP__", str(MIN_PUNKTE))
        .replace("__MAXG__", str(MAX_GEMEINDEN))
        .replace("__JMIN__", str(JAHR_MIN))
        .replace("__JMAX__", str(JAHR_MAX)))

class JahresFilter(MacroElement):
    def __init__(self, html_code, js_code):
        super().__init__()
        self._name = "JahresFilter"
        self.html_code = html_code
        self.js_code = js_code
        self._template = Template(
            "{% macro html(this, kwargs) %}{{ this.html_code }}{% endmacro %}"
            "{% macro script(this, kwargs) %}{{ this.js_code }}{% endmacro %}"
        )

karte.add_child(JahresFilter(HTML, JS))   # nach den GeoJSON-Layern hinzufügen

# 8) Speichern und öffnen
karte.save("schweiz_gemeinden.html")
webbrowser.open("schweiz_gemeinden.html")