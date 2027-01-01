import sqlite3
import pandas as pd
import numpy as np
import geopandas as gpd
from pathlib import Path
from matplotlib.colors import ListedColormap
import webbrowser # zum automatischen öffnen der karten html
from shapely.geometry import LineString # für den Track (Linie)
import datetime as dt
import time
import streamlit as st


#------------------------#
#   Datenbank einlesen   #
#------------------------#

@st.cache_data()
def daten_laden(year):
    connection = sqlite3.connect('project27.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert
    df_pos = pd.read_sql_query("""SELECT activity_id, position_lat, position_long, timestamp FROM records
                            WHERE position_lat IS NOT NULL AND position_long IS NOT NULL
                            AND timestamp LIKE ?""", # keine Dateien ohne GPS
                                connection, params=[f"{year}%"])
    connection.close()
    return df_pos

@st.cache_data()
def karte_erstellen(year):
    print("Karten werden geladen")
    df_pos = daten_laden(year)

    # -----------------------------#
    #   Dataframes aufbbereiten    #
    # -----------------------------#

    df_pos = gpd.GeoDataFrame(df_pos,
                            geometry=gpd.points_from_xy( # nimmt aus zwei Spalten die Werte und macht daraus eine Spalte und bezeichnet sie als die geometry-Spalte von GeoPandas
                                df_pos["position_long"], df_pos["position_lat"]), crs="EPSG:4326", # Koordinatensystemtyp EPSG:4326 ist Grad: bspw. 8.33855 46.56204 (ACHTUNG Reihenfolge: zuerst long dann lat). Hier muss man bestimmen welchem Typ die Koordinaten entsprechen
                                ).to_crs("EPSG:2056") # Da sie 4326 sind müssen sie in 2056 umgewandelt werden wie die Gemeinde Daten (2056 ist Meter, 2600000/1200000 ist der Referenzpunkt alte Sternware Bern, 2600001/1200000 istt bspw. 1 Meter östlich davon)
                                                    # Meter eignet sich nur um die Schweiz herum da sonst die Zahlen viel zu gross würden, weltweit ist Grad deshalb besser, für Schweizer Daten Meter da einfacher zu handhaben/berechnen

    gemeinden = gpd.read_file("gemeinden_see.gpkg", layer="gemeinden") # in anderem Skript aufbereitet

    kantone = gpd.read_file("swissBOUNDARIES3D_1_5_LV95_LN02.gpkg", layer="tlm_kantonsgebiet") # Layer mit Kantonsgrenzen

    see = gpd.read_file("gemeinden_see.gpkg", layer="see") # in anderem Skript aufbereitet



    #----------------------------------#
    #   besuchte Gemeinden markieren   #
    #----------------------------------#

    # Hier passiert die Zuordnung der GPS Punkte zu den Gemeinden
    # zuordnung ist ein gdf, pro record eine Zeile mit geometry UND bfs_nummer (und weiteren Merkmalen)
    zuordnung = gpd.sjoin(df_pos, gemeinden, how="inner", predicate="within") # erstes Argument: df dessen Zeilen behalten werden (hier records)
                                                                            # zweites Argument: von hier kommen die Spalten wie Name, BFS-Nummer
                                                                            # drittes Argument: inner = nur Punkte die in einer Gemeinde liegen bleiben (bspw. Ausland oder See fällt weg, bei "left" würden sie als NaN bleiben)
                                                                            # viertes Argument: "within" = 1. Argument (Punkte) im 2. Argument (Gemeinde), alternativ "intersects"=berühren oder "contains"=umgekehrtes within
    # Series mit Gemeinden bzw. deren bfs_nummer und wie oft sie in Zuordnung vorkommen
    gesamt = zuordnung.groupby("bfs_nummer").size() # .groupby erzeug ein Objekt im Zwischenspeicher bestehend aus Listen jeder bfs_nummer, size() zählt die Länge jede dieser Listen, heraus kommt eine Series mit bfs_nummer 342 = 34, bfs_nummer 562 = 123 usw.
    bfs_liste = gesamt[gesamt >= 3].index.tolist() # einne Liste mit allen bfs_nummernn die mindestens drei Mal in gesamt vorkommen (3 gewählt damit wenn man an eine Grenze fährt nicht fälschlicherweise die Gemeinde gezählt wird, evtl. erhöhen)
    gemeinden["besucht"] = gemeinden["bfs_nummer"].isin(bfs_liste) # isin() liefert True oder False. Bei True wird die entsprechende Zeile zu gemeinden["besucht"] hinzugefügt

    zuordnung["timestamp"] = pd.to_datetime(zuordnung["timestamp"], utc=True) # Strings samt Offset (+01:00 usw.) einlesen und auf UTC vereinheitlichen, als pd:Datetime abspeichern
    erster_besuch = zuordnung.groupby("bfs_nummer")["timestamp"].min() # Pro record eine Karteikarte. Groupby macht pro bfs_nummer einenn Stapel. Man schaut nur auf den timestamp Wert jeder Karte.
                                                                    # Man nimmt pro Stapel jene mit dem kleinsten timestamp. Man hat jetzt pro bfs_nummer eine Karte mit nur dem timestamp drauf.
                                                                    # Daraus wird eine pandas Series [erster_besuch], bfs_nummer als Index, timestamp als Wert.
    erster_besuch = erster_besuch.dt.tz_convert("Europe/Zurich").dt.strftime('%d. %b %Y') # in Zürcher Zeit umrechnen (gleicher Zeitpunkt, andere Uhrzeit), dann als Text im Format Tag. Monat Jahr ausgeben.
    gemeinden["erster_besuch"] = gemeinden["bfs_nummer"].map(erster_besuch) # die Werte aus der Series (index=bfs_nummer) in der entsprechenden Zeile (bfs_nummer) als neue Spalte "erster_besuch" im df gemeinden eintragen
    # gemeinden.to_file('gemeinden_see.gpkg', driver='GPKG', layer='gemeinden')
    # gemeinden = gpd.read_file("gemeinden_see.gpkg", layer="gemeinden")


    #-------------------------------------#
    #   Track testen                      #
    #-------------------------------------#

    gemeinden_track = zuordnung.sort_values("timestamp") # Punkte sortieren damit es eine fortlaufende Linie gibt wenn Punkte verbinden werden
    gemeinden_track = gemeinden_track.iloc[::10] # gleiches wie [0:len(df):10] von Anfang bis Ende deshalb kann man die ersten beiden weglassen. Nur jeder 10te Punkt
    track = (
        gemeinden_track.groupby("activity_id")["geometry"]
        .apply(lambda x: LineString(x.tolist()) if len(x) > 1 else None)
        .dropna()  # Tracks mit nur einem Punkt entfernen, da Linien mind. 2 brauchen
        .reset_index()
    )
    track = gpd.GeoDataFrame(track, geometry="geometry", crs=zuordnung.crs)
    track.to_file('gemeinden_see.gpkg', driver='GPKG', layer='track')
    track = gpd.read_file("gemeinden_see.gpkg", layer="track")



    #---------------------#
    #   Karte erstellen   #
    #---------------------#


    tooltip = ["name", "bfs_nummer", "kantonsnummer", "erster_besuch"]
    karte = gemeinden.explore("besucht", # Variale die die Farbe der Gemeinde bestimmt
                            vmin=0, vmax=1, # Skala von "besucht"
                            legend=False,
                            tiles=None, # tiles sind die Hintergrundkacheln, None = grau (alternativ String eines Kartenanbieters für eine Karte bspw. "OpenStreetMap")
                            tooltip=tooltip, # Tooltip-Inhalte aus der oben erstelltenn Liste
                            highlight=False, # wenn man mit der Maus über die Gemeinde fährt
                            cmap=ListedColormap(["white", "lime"]), # geht nur wenn die Variable "besucht" True und False
                            style_kwds={"color": "black", "weight": 0.4}, # style_kwds regelt die Linien
                            map_kwds={"zoom_snap": 0.1,}, # default 1, Zwischenstufen beim Zoomen mit Mausrad
                            )

    kantone.explore( # legt eine neue Ebene an, wird mit m=karte zu karten weiter oben hinzugefügt. Ebene katone ist oben weil später im Code
        m=karte, style_kwds={"color": "black", "weight": 0.9, "fill": False},
        tooltip=False, popup=False, highlight=False,)

    see.explore(m=karte,style_kwds={"color": "blue", "weight": 0, "fill": True, "fillOpacity": 1}, highlight=False) # see wird über die bisherigen Layer drübergelegt

    track.explore(m=karte, style_kwds={"color": "red", "weight": 2, "opacity": 0.8}, tooltip=False, popup=False, highlight=False,)


    # karte.save("eigene_karte.html")
    # webbrowser.open("eigene_karte.html")

    karte_html = karte.get_root().render()


    return karte_html


# karte_erstellen(2027)
