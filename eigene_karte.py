import sqlite3
import pandas as pd
import geopandas as gpd
from pathlib import Path
from matplotlib.colors import ListedColormap
import webbrowser



# connection = sqlite3.connect('project27.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert
# df = pd.read_sql_query("SELECT * from records", connection)



gemeinden = gpd.read_file("swissBOUNDARIES3D_1_5_LV95_LN02.gpkg", # in der .gpkg sind alle Dateien der Karte, ähnlich einer Exceldatei
                          layer="tlm_hoheitsgebiet") # der Layer ist wie eine Tabellenblatt in Excel, dieses hier bbeihaltet die Gemeindegrenzen und Daten dazu (andere in der Datei enthaltene Layer Kanton oder Bezirksdaten usw.)


gemeinden = gemeinden.set_index("name") # Gemeindenamen als Index
besucht = False # Platzhalter, färbt die Gemeindefläche ein
gemeinden["besucht"] = besucht # Spalte zum GeoDataFrame hinzufügen
gemeinden.loc[gemeinden["bfs_nummer"] == 351, "besucht"] = True # Bern zum testen, Wichtig: .loc verwenden df.loc[zeile, spalte]
tooltip = ["name", "bfs_nummer", "kantonsnummer"]

karte = gemeinden.explore("besucht", # Variale die die Farbe der Gemeinde bestimmt
                          vmin=0, vmax=1, # Skala von "besucht"
                          legend=False,
                          tiles=None, # tiles sind die Hintergrundkacheln, None = grau (alternativ String eines Kartenanbieters für eine Karte bspw. "OpenStreetMap")
                          tooltip=tooltip, # Tooltip-Inhalte aus der oben erstelltenn Liste
                          cmap=ListedColormap(["white", "lime"]), # geht nur wenn die Variable "besucht" True und False
                          style_kwds={"color": "black", "weight": 0.4}, # style_kwds regelt die Linien
                          )

karte.save("eigene_karte.html")
webbrowser.open("eigene_karte.html")
