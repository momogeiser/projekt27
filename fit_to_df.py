###################################
# Import fit tcx to Dataframe     #
###################################


import os
import datetime
import pandas as pd
import glob
import xml.etree.ElementTree as ET
from fitparse import FitFile
import funktionen
import sqlite3
import numpy as np
import re  # zum Bereinigen von Strings
import traceback  # zum debuggen
from pathlib import Path  # für
import time
import sqlite3
import streamlit as st
# import download_activities


def daten_to_db():
    start = time.perf_counter()  # zum Messen wie lange das Skript dauert

    # download_activities.sync()

    # Automatischer Pfad damit es auf Mac und PC geht
    BASE_DIR = Path(__file__).parent  # Ordner, in dem das Skript liegt
    DATEN_DIR = BASE_DIR / "Daten"  # Unterordner "Daten"

    # lesen von allen Dateinamen, wegen recursive=True liest es auch in allen Unterordner (und unterunterordner usw.)
    # in files_pfad sind die Dateinamen inkl. Pfad als Name abgespeichert
    files_pfad = (
        glob.glob(f"{DATEN_DIR}/**/*.fit", recursive=True)
        + glob.glob(f"{DATEN_DIR}/**/*.tcx", recursive=True)
        + glob.glob(f"{DATEN_DIR}/**/*.gpx", recursive=True)
    )





    # Duplikatskontrolle anhand der Namen
    # aus der Datenbank alle filenames in eine Liste speichern. Dann hier filenames minus filenames_db. So werden nur neue Dateien importiert. Sollte einmal eine Datei umbenannt werden, wird sie importiert fällt aber unten bei der Duplikatskontrolle über den Timestamp wieder raus
    connection = sqlite3.connect("project27.db")  # Datenbank wird neu ertellt wenn sie nicht schon existiert
    vorhandene_files = pd.read_sql_query("""SELECT filename FROM activities""", connection,)
    vorhandene_files = vorhandene_files["filename"].to_list()
    neue_files = [str(Path(pfad).relative_to(DATEN_DIR)) for pfad in files_pfad]
    filenames = [item for item in neue_files if item not in vorhandene_files]
    # filenames = [pfad.split("Daten\\")[1] for pfad in files_pfad] # das hier löschen wenn der obere Block wieder aktiviert wird

    print(filenames)



    fehlerhafte_dateien = []  # Liste mit Dateien die nicht geladen werden konnten (bspw. fehlerhaftes Datum usw.)
    anzahl_fehlerhafte_dateien = 0

    # für den Print wie viele schon importiert wurden
    anzahl_importe = 0


    liste_der_record_dfs = []  # in dieser Liste werden alle Dataframes als Dataframes abgespeichert [df1, df2, df3, ...]
    df_alle_records = (
        pd.DataFrame()
    )  # die Liste liste_der_record_dfs wird dann hierrein geladen und man hat einen finalen df mit allen Aktivitäten
    liste_der_gesamtdaten_dfs = (
        []
    )  # in dieser Liste werden alle Dataframes als Dataframes abgespeichert [df1, df2, df3, ...]
    df_alle_gesamtdaten = (
        pd.DataFrame()
    )  # die Liste liste_der_gesamtdaten_dfs wird dann hierrein geladen und man hat einen finalen df mit allen Aktivitäten




    for file in filenames:
        
        try:  # falls eine Datei nicht geladen werden kann weil bspw. ein ungültiges Datum usw.

            # Für Duplikatscheck
            filename = file # für die Duplikatskontrolle (damit nur Dateien importiert werden, die mit diesem Namen noch nie importiert wurden)

            if file.endswith(".tcx"):

                #########################
                #       Tcx-Files       #
                #########################

                # # Datei einlesen und als tcx Objekt abspeichern
                tree = ET.parse(f"{DATEN_DIR}\\{file}")
                # # Wurzel des XML-Baums aus tcx Objekt abspeichern, darin kann man auf Daten zugreifen
                root = tree.getroot()

                # # die url ist ein Namespace dieses Dokuments (steht ganz am Anfang vom file)
                # # verschiedene Daten haben teilweise verschiedene Namespaces
                # # abspeichern im Dictionary ns bspw. mit dem Key "tcx" damit man später nur tcx: und den <Tag>
                # # schreiben muss anstatt ständig die ganze url. Ich benötige zwei Namespaces:
                ns = {
                    "tcx": "http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2",
                    "ns3": "http://www.garmin.com/xmlschemas/ActivityExtension/v2",
                }


                # -------------------------------- #
                #  Sportart Kontrolle (TCX)        #
                # -------------------------------- #

                sport = root.find(".//tcx:Activity", ns).get("Sport")
                bike_arten = ["cycling", "Biking", "Rad", "Bike", ]
                if sport not in bike_arten:
                    print(f"nicht importiert: {sport} (TCX)")
                    continue

                # -------------------------------- #
                #  Aufbereiten der Records (TCX)   #
                # -------------------------------- #

                trackpoints = tree.findall(".//tcx:Trackpoint", ns)

                alle_werte_records = []  # Liste für Werte der einzelnen Trackpoints bzw. Sekunden

                for tp in trackpoints:  # loop durch alle Trackpoints
                    time_el = tp.find("tcx:Time", ns)  # den Eintrag mit dem Tag Time
                    lat_el = tp.find(
                        ".//tcx:Position/tcx:LatitudeDegrees", ns
                    )  # Eintrag mit Position, darin den Eintrag Latitude - beide im selben Namespace tcx
                    long_el = tp.find(".//tcx:Position/tcx:LongitudeDegrees", ns)
                    alt_el = tp.find(".//tcx:AltitudeMeters", ns)
                    dist_el = tp.find(".//tcx:DistanceMeters", ns)
                    hr_el = tp.find(".//tcx:HeartRateBpm/tcx:Value", ns)
                    cadence_el = tp.find(".//tcx:Cadence", ns)
                    bike_cadence_el = tp.find(".//tcx:Cadence/tcx:Value", ns)
                    run_cadence_el = tp.find(".//tcx:Extensions/ns3:TPX/ns3:RunCadence", ns)
                    cadence = funktionen.erstes_nicht_none(
                        cadence_el, bike_cadence_el, run_cadence_el
                    )  # drei unterschiedliche Kadenzen in tcx
                    speed_el = tp.find(".//tcx:Extensions/ns3:TPX/ns3:Speed", ns)  # hier zwei verschiedene Namespaces
                    pwr_el = tp.find(".//tcx:Extensions/ns3:TPX/ns3:Watts", ns)

                    record = {
                        # .text ist ein Attribut des ET Objekts, das nur den Text zwischen den Tags zurückgibt, sonst würde das ganze Objekt gespeichert werden
                        # if time_el is not None else None, ist die überprüfung von NaN, würde sonst zu Fehler und Abbruch füren, so schreibt es einfach NaN hin wenn
                        # der Wert fehlt im Trackpoint
                        "filename": filename,
                        "file_type": "tcx",
                        "timestamp": time_el.text if time_el is not None else None,
                        "position_lat": lat_el.text if lat_el is not None else None,
                        "position_long": long_el.text if long_el is not None else None,
                        "altitude": alt_el.text if alt_el is not None else None,
                        "distance": dist_el.text if dist_el is not None else None,
                        "puls": hr_el.text if hr_el is not None else None,
                        "cadence": cadence.text if cadence is not None else None,
                        "speed": speed_el.text if speed_el is not None else None,
                        "power": pwr_el.text if pwr_el is not None else None,
                    }

                    alle_werte_records.append(record)  # Werte zu einer Liste hinzufügen

                if alle_werte_records[0]["position_lat"] == None:
                    print("kein GPS")
                    continue


                df_records_tcx = pd.DataFrame(alle_werte_records)
                df_records_tcx = df_records_tcx.drop_duplicates(
                    subset=["timestamp"]
                )  # vor und nach der <Lap> hat es je ein identischer record
                df_records_tcx["timestamp"] = pd.to_datetime(df_records_tcx["timestamp"], errors="coerce", utc=True)
                df_records_tcx["timestamp"] = df_records_tcx["timestamp"].dt.tz_convert("Europe/Zurich")

                numeric_cols = [
                    "position_lat",
                    "position_long",
                    "altitude",
                    "distance",
                    "puls",
                    "cadence",
                    "speed",
                    "power",
                ]
                df_records_tcx[numeric_cols] = df_records_tcx[numeric_cols].apply(pd.to_numeric, errors="coerce")

                # Steigung für jeden Record (geglättet mit 5s vor und nachher)
                df_records_tcx["altitude_glatt"] = df_records_tcx["altitude"].rolling(window=10, center=True, min_periods=1).mean() # .rolling(window = Grösse des Fensters in Anzahl records
                                                                                                                                            # center = 5r hinter und or dem record, default wäre nur zurück (hier 10records zurück)
                                                                                                                                            # min_preiods = damit es am Anfang und Ende keine NaN gibt
                                                                                                                                            # Ergebnis ist ein rolling_objekt mit 10 Werten, darauf mean() angewendet ergibt den geglätteten Höhenwert
                diff_alt_g = df_records_tcx["altitude_glatt"].diff() # ergibt pd.series mit Differenz der einzelnen Zeilen, erster Wert ist NaN (.diff(-1) würde mit dem nächsten Wert vergleichen, letzter Wert folglich NaN und nicht erster)
                diff_dist = df_records_tcx["distance"].diff()
                df_records_tcx["Steigung"] = (diff_alt_g / diff_dist * 100).replace(
                    [np.inf, -np.inf], np.nan) # falls von einem record zum nächsten keine Distanz (dist=0) würde es "inf" (infinity) geben wegen Division durch Null. Gibt Fehler. hier Replace diese inf Werte mit NaN
                

                # Aktivitäts ID für jeden Record dieselbe
                activity_id = re.sub(r"\D", "", str(df_records_tcx["timestamp"][0]))[
                    :-4
                ]  # id=datum und uhrzeit des ersten record als string. r"\D" ersetzt alle nicht Zahlen durch "". [:-4] löscht die letzten vier Zahlen (Zeitzone)
                df_records_tcx.insert(loc=1, column="activity_id", value=activity_id)

                # -------------------------------- #
                #  Aufbereiten der Runden (TCX)    #
                # -------------------------------- #

                # Die Runden-Daten werden zwar berechnet und in df_runden_tcx gespeichert, jedoch zurzeit nicht verwendet
                # Es wird in den Records vermerkt, zu welcher Runde der Record gehört, mehr nicht.

                laps = tree.findall(".//tcx:Lap", ns)

                alle_runden_tcx = []  # Liste für Werte der einzelnen Runden
                runden_dauer = []

                for lp in laps:  # loop durch alle Laps
                    # In der Wurzel mit .find() nach Attribut aus dem Tag Activity suchen und mit .get() Attributwert auslesen
                    # Activity = Tag ; Sport = Attribut davon ; Running = Attributwert von Sport
                    sportart = root.find(".//tcx:Activity", ns).get("Sport")
                    sub_sport = None
                    lap_start = lp.get("StartTime")
                    lp_dauer_n = lp.find(".//tcx:TotalTimeSeconds", ns)  # nettozeit
                    lp_distance = lp.find(".//tcx:DistanceMeters", ns)
                    lp_max_speed = lp.find(".//tcx:MaximumSpeed", ns)
                    lp_calories = lp.find(".//tcx:Calories", ns)
                    lp_avg_hr = lp.find(".//tcx:AverageHeartRateBpm/tcx:Value", ns)
                    lp_max_hr = lp.find(".//tcx:MaximumHeartRateBpm/tcx:Value", ns)
                    lp_avg_cad = lp.find(".//tcx:Cadence", ns)
                    lp_avg_speed = lp.find(".//tcx:Extensions/ns3:LX/ns3:AvgSpeed", ns)
                    lp_max_cad = lp.find(".//tcx:Extensions/ns3:LX/ns3:MaxBikeCadence", ns)
                    lp_avg_pwr = lp.find(".//tcx:Extensions/ns3:LX/ns3:AvgWatts", ns)
                    lp_max_pwr = lp.find(".//tcx:Extensions/ns3:LX/ns3:MaxWatts", ns)

                    runden = {
                        "runden_timestamp_start": lap_start if lap_start is not None else None,
                        "runden_dauer_netto": lp_dauer_n.text if lp_dauer_n is not None else None,  # netto
                        "runden_distance": lp_distance.text if lp_distance is not None else None,
                        "runden_max_speed": lp_max_speed.text if lp_max_speed is not None else None,
                        "runden_calories": lp_calories.text if lp_calories is not None else None,
                        "runden_avg_puls": lp_avg_hr.text if lp_avg_hr is not None else None,
                        "runden_max_puls": lp_max_hr.text if lp_max_hr is not None else None,
                        "runden_avg_cadence": lp_avg_cad.text if lp_avg_cad is not None else None,
                        "runden_avg_speed": lp_avg_speed.text if lp_avg_speed is not None else None,
                        "runden_max_cadence": lp_max_cad.text if lp_max_cad is not None else None,
                        "runden_avg_power": lp_avg_pwr.text if lp_avg_pwr is not None else None,
                        "runden_max_power": lp_max_pwr.text if lp_max_pwr is not None else None,
                        "sport": sportart if sportart is not None else None,
                        "sub_sport": sub_sport if sub_sport is not None else None,
                        
                        # TODO: position bei timestamp_start hinzufügen
                        "runden_start_position_lat": 0,
                        "runden_start_position_long": 0,
                        
                    }
                    alle_runden_tcx.append(runden)
                df_runden_tcx = pd.DataFrame(alle_runden_tcx)

                df_runden_tcx["runden_timestamp_start"] = pd.to_datetime(
                    df_runden_tcx["runden_timestamp_start"], errors="coerce", utc=True
                )
                df_runden_tcx["runden_timestamp_start"] = pd.to_datetime(
                    df_runden_tcx["runden_timestamp_start"].dt.tz_convert("Europe/Zurich")
                )

                # ---------- Hinzufügen eines Lap-Index zu den Records ---------- #
                df_runden_tcx["timestamp"] = df_runden_tcx["runden_timestamp_start"]  # timestamp Variable erstellen
                df_runden_tcx["lap"] = df_runden_tcx.index  # Index als Spalte "lap" ist später die Rundenbezeichnung
                df_runden_tcx["lap"] = df_runden_tcx["lap"] + 1  # Plus 1 da Index bei 0 beginnt
                df_records_tcx = pd.merge(
                    df_records_tcx, df_runden_tcx[["lap", "timestamp"]], on="timestamp", how="left"
                )  # lap hinzufügen
                df_records_tcx["lap"] = df_records_tcx["lap"].ffill()
                df_runden_tcx = df_runden_tcx.drop(["timestamp"], axis=1)

                # --------------------------------------------------------------- #

                runden_verstrichene_zeit = []
                for i in range(len(df_runden_tcx)):
                    if i < (len(df_runden_tcx) - 1):
                        runden_verstrichene_zeit.append(
                            (df_runden_tcx["runden_timestamp_start"][i + 1] - df_runden_tcx["runden_timestamp_start"][i]).total_seconds()
                        )
                    else:
                        runden_verstrichene_zeit.append(
                            (
                                df_records_tcx["timestamp"].iloc[len(df_records_tcx["timestamp"]) - 1]
                                - df_runden_tcx["runden_timestamp_start"][i]
                            ).total_seconds()
                        )

                laps_grouped = df_records_tcx.groupby("lap")
                max_alt_lap = laps_grouped["altitude"].max()
                min_alt_lap = laps_grouped["altitude"].min()

                # Anfang: Runden Elevation P und N ################################################

                anstieg_pro_runde = []
                abstieg_pro_runde = []

                # beim Iterieren über ein groupby Objekt bekommt man immer ein Paar zurück: den Namen und die Untergruppe (das ist ein tupel).
                # hier also die Gruppennummer 1,2,3... als Name wie er im Dataframe drinsteht und den Dataframe dieser Gruppe erster Durchgang (1, df_Runde1)
                # zweiter Durchgang (2, df_Runde2), immer ein Tupel bestehend aus Name und Inhalt.
                # Auch wenn man in der Schleife eine der beiden Sachen nicht benötigt (hier Rundennummer) muss man sie hinschreiben.
                # Man kann irgendetwas hinschreiben, Konvention wenn man sie nicht braucht ist eigentlich _ also: "for _, gruppen_df in laps_grouped:"
                for runde, gruppen_df in laps_grouped:
                    diff = gruppen_df["altitude"].diff()
                    anstieg_pro_runde.append(diff[diff > 0].sum())
                    abstieg_pro_runde.append(diff[diff < 0].sum() * -1)

                # Ende: Runden Elevation P und N ################################################

                pwr_np_lap = funktionen.normalised_power(
                    df_records_tcx, df_runden_tcx
                )  # df aller records zwingend, df der runden optional für runden np

                vi_lap = []
                for i in range(len(alle_runden_tcx)):
                    try:
                        vi_lap.append(float(pwr_np_lap[i]) / float(alle_runden_tcx[i]["runden_avg_power"]))
                    except:
                        vi_lap.append(None)
                df_runden_tcx["runden_verstrichene_zeit"] = runden_verstrichene_zeit
                df_runden_tcx["runden_normalized_power"] = pwr_np_lap
                df_runden_tcx["runden_vi"] = vi_lap
                df_runden_tcx["runden_max_alt"] = max_alt_lap
                df_runden_tcx["runden_min_alt"] = min_alt_lap


                # TODO: nicht mit try/except sondfern mit if not NAN oder so
                try:
                    df_runden_tcx["runden_total_ascent"] = anstieg_pro_runde
                    df_runden_tcx["runden_total_descent"] = abstieg_pro_runde
                except:
                    df_runden_tcx["runden_total_ascent"] = [0]*len(df_runden_tcx) # Manche TCX haben zwar Runden aber NaN bei den Höhenmeter, ergibt Indexproblem wegen der Länge der Listen
                    df_runden_tcx["runden_total_descent"] = [0]*len(df_runden_tcx)

                


                numeric_cols = [
                    "runden_dauer_netto",
                    "runden_verstrichene_zeit",
                    "runden_distance",
                    "runden_max_speed",
                    "runden_calories",
                    "runden_avg_puls",
                    "runden_max_puls",
                    "runden_avg_cadence",
                    "runden_avg_speed",
                    "runden_max_cadence",
                    "runden_avg_power",
                    "runden_max_power",
                    "runden_normalized_power",
                    "runden_vi",
                    "runden_max_alt",
                    "runden_min_alt",
                    "runden_total_ascent",
                    "runden_total_descent",
                ]
                df_runden_tcx[numeric_cols] = df_runden_tcx[numeric_cols].apply(pd.to_numeric, errors="coerce")

                df_runden_tcx["runden_avg_vam"] = (df_runden_tcx["runden_total_ascent"] - df_runden_tcx["runden_total_descent"]) / df_runden_tcx["runden_dauer_netto"] * 3600


                # ----------------------------- #
                #  Laps zu Records hinzufügen   #
                # ----------------------------- #
                
                gewuenschte_spalten_laps_tcx = [
                    'lap',
                    'runden_timestamp_start',
                    'runden_dauer_netto',
                    'runden_distance',
                    'runden_max_speed',
                    'runden_calories',
                    'runden_avg_puls',
                    'runden_max_puls',
                    'runden_avg_cadence',
                    'runden_avg_speed',
                    'runden_max_cadence',
                    'runden_avg_power',
                    'runden_max_power',
                    'sport',
                    "sub_sport",
                    'runden_verstrichene_zeit',
                    'runden_normalized_power',
                    'runden_vi',
                    'runden_max_alt',
                    'runden_min_alt', 
                    'runden_total_ascent',
                    'runden_total_descent',
                    "runden_start_position_lat",
                    "runden_start_position_long",
                    "runden_avg_vam",]

                df_records_tcx = df_records_tcx.drop("lap", axis=1) # darf nicht in beiden DFs sein oder wenn doch dann muss es bbeim merge in das "on = timestamp"
                df_runden_tcx["timestamp"] = df_runden_tcx["runden_timestamp_start"]
                df_records_merged_tcx = pd.merge(df_records_tcx, df_runden_tcx, on="timestamp", how="left")
                df_records_merged_tcx[gewuenschte_spalten_laps_tcx] = df_records_merged_tcx[
                    gewuenschte_spalten_laps_tcx
                ].ffill()
                # lap als erste Spalte nach den records (nur zum testen im Excel damit es übersichtlicher ist)
                col = df_records_merged_tcx.pop("lap")  # lap aus dem df nehmen und in col abspeichern
                position = (
                    len(df_records_tcx.columns) - 1
                )  # hinter die records, - 1 weil Index in Excel eine zusätzliche Spalte ist                
                df_records_merged_tcx.insert(position, "lap", col)  # col an der Stelle 16 zum df hinzufügen

                # --------------------------------------- #
                #  Aufbereiten der Aktivitätsdaten (TCX)  #
                # --------------------------------------- #

                activity_daten_tcx = []

                sportart = root.find(".//tcx:Activity", ns).get("Sport")
                sub_sport = None # gibt es nicht in TCX braucht es aber für merge mit FIT
                try:
                    device = root.find(".//tcx:Creator/tcx:Name", ns).text
                except:
                    device = None
                distanz = df_runden_tcx["runden_distance"].sum()
                dauer_n = df_runden_tcx["runden_dauer_netto"].sum()
                dauer_b = (df_records_tcx["timestamp"].iloc[-1] - df_records_tcx["timestamp"].iloc[0]).seconds
                speed = distanz / dauer_n
                max_speed = df_runden_tcx["runden_max_speed"].max()
                kalorien = df_runden_tcx["runden_calories"].sum()
                max_puls = df_runden_tcx["runden_max_puls"].max()
                max_cadence = df_runden_tcx["runden_max_cadence"].max()
                max_power = df_runden_tcx["runden_max_power"].max()
                puls = df_records_tcx.loc[df_records_tcx["puls"] != None, "puls"].mean()
                power = df_records_tcx.loc[df_records_tcx["power"] != None, "power"].mean()
                cadence = df_records_tcx.loc[df_records_tcx["cadence"] != 0, "cadence"].mean()
                # loc benötigt 2 werte (welche zeile, welche spalte). erster Wert
                # hier eine pd.series wo nur werte drin sind die > o sind. in diesen zeilen nimmt es dann cadence. .mean() macht den ø
                diff = df_records_tcx[
                    "altitude"
                ].diff()  # diff() berechnet aktueller Wert minus vorheriger in dieser Spalte und speichert es in einer Pandas Series ab
                ascent = (
                    diff[diff < 0].sum() * -1
                )  # <0 da der nächste Wert grösser sein soll, also ein Anstieg darstellt. Multiplizieren mit -1
                # um das Vorzeichen zu ändern da Anstieg positiv sein sollte und die Summe der Differenzen zum nächsten
                # Punkt in dieser Berechnung negativ ist
                descent = diff[diff > 0].sum()
                max_alt = max(df_records_tcx["altitude"])
                min_alt = min(df_records_tcx["altitude"])
                
                vam = (ascent / (dauer_n / 3600))

                pwr_np = funktionen.normalised_power(
                    df_records_tcx
                )  # df aller records zwingend, df der runden optional für runden np
                vi = pwr_np / power

                # FTP vom letzten Training
                # julianday ist eine Zahl mit Nachkommastelle für ein Datum beginnend mit 1. Januar 4713 v. Chr.
                # in der Zeile davor wurde sortiert nach der geringsten Differenz zum Datum des Trainings, hier nur den ersten Wert nehmen um das letzte (oder evtl. nächste) Training zu erhalten
                # params immer in der Reihenfolge wie sie da stehen, deshalb params=[] als Liste falls es mehrere geben würde
                try:
                    ftp = pd.read_sql_query(""" SELECT threshold_power
                                                FROM activities
                                                WHERE threshold_power IS NOT NULL
                                                ORDER BY ABS(julianday(?)-julianday(timestamp))
                                                LIMIT 1""",
                                                connection, params=[(df_records_tcx["timestamp"][0]).strftime('%Y-%m-%d')])
                    ftp = ftp.iloc[0, 0]
                    intensity_factor = pwr_np / ftp if pwr_np is not None else None
                    training_stress_score = intensity_factor ** 2 * dauer_n / 3600 * 100 # IF^2 * dauer in h * 100
                except:
                    ftp = None
                    intensity_factor = None
                    training_stress_score = None

                a_daten_tcx = {
                    "file_type": "tcx",
                    "filename": filename,
                    "activity_id": activity_id,
                    "timestamp": df_records_tcx["timestamp"][0],
                    "start_position_lat": df_records_tcx["position_lat"].iloc[10], # erst nach 10s zur Sicherheit wenn am Anfang kein GPS
                    "start_position_long": df_records_tcx["position_long"].iloc[10],
                    "end_position_lat": df_records_tcx["position_lat"].iloc[-1],
                    "end_position_long": df_records_tcx["position_long"].iloc[-1],
                    "sport": sportart if sportart is not None else None,
                    "sub_sport": sub_sport if sub_sport is not None else None,
                    "device": device if device is not None else None,
                    "total_distance": distanz if distanz is not None else None,
                    "dauer": dauer_n if dauer_n is not None else None,
                    "verstrichene_zeit": dauer_b if dauer_b is not None else None,
                    "avg_speed": speed if speed is not None else None,
                    "max_speed": max_speed if max_speed is not None else None,
                    "total_calories": kalorien if kalorien is not None else None,
                    "total_work": dauer_n*power if dauer_n*power is not None else None,
                    "max_puls": max_puls if max_puls is not None else None,
                    "max_cadence": max_cadence if max_cadence is not None else None,
                    "max_power": max_power if max_power is not None else None,
                    "avg_puls": puls if puls is not None else None,
                    "avg_power": power if power is not None else None,
                    "avg_cadence": cadence if cadence is not None else None,
                    "total_ascent": ascent if ascent is not None else None,
                    "total_descent": descent if descent is not None else None,
                    "max_alt": max_alt if max_alt is not None else None,
                    "min_alt": min_alt if min_alt is not None else None,
                    "avg_vam": vam if vam is not None else None,
                    "normalized_power": pwr_np if pwr_np is not None else None,
                    "vi": vi if vi is not None else None,
                    "ftp": ftp if ftp is not None else None,
                    "intensity_factor": intensity_factor if intensity_factor is not None else None,
                    "tss": training_stress_score if training_stress_score is not None else None,
                    "num_laps": len(df_runden_tcx) if len(df_runden_tcx) is not None else None,

                }

                activity_daten_tcx.append(a_daten_tcx)
                df_gesamtdaten_tcx = pd.DataFrame(activity_daten_tcx)
                liste_der_gesamtdaten_dfs.append(df_gesamtdaten_tcx)

                # Records
                liste_der_record_dfs.append(df_records_merged_tcx)

                anzahl_importe += 1
                print(f"Importiert: {anzahl_importe} (tcx)")

            elif file.endswith(".fit"):

                #########################
                #       Fit-Files       #
                #########################

                fitfile = FitFile(f"{DATEN_DIR}\\{file}")

                # -------------------------------- #
                #  Sportart Kontrolle (FIT)        #
                # -------------------------------- #

                sport = []
                sub_sport = []
                try:
                    for s in fitfile.get_messages("session"):
                        values = s.get_values()
                        sport.append(values["sport"])
                        try:
                            sub_sport.append(values["sub_sport"])
                        except:
                            pass
                except:
                    print(f"Fehler bei {filename}")
                bike_arten = ["cycling", "Biking", "Rad", "Bike", ]
                outdoor = ["mountain", "road", "generic"]
                if sport[0] not in bike_arten:
                    print(f"nicht importiert: {sport[0]} (FIT)")
                    continue
                try:
                    if sub_sport[0] not in outdoor:
                        print(f"nicht importiert: {sub_sport[0]} (FIT)")
                        continue
                except:
                    pass
                if "start_position_lat" not in values or values["start_position_lat"] == None:
                    print(f"nicht importiert: kein GPS (FIT)")
                    continue



                # -------------------------- #
                #  Profil Daten              #
                # -------------------------- #

                user_profile = []
                for q in fitfile.get_messages("user_profile"):
                                values = q.get_values()
                                user_profile.append(values)

                alle_user_profile = []
                for user_profil in fitfile.get_messages("user_profile"):
                    values = user_profil.get_values()
                    alle_user_profile.append(values)
                df_user_profile = pd.DataFrame(alle_user_profile)

                alle_zones_target = []
                for zones_target in fitfile.get_messages("zones_target"):
                    values = zones_target.get_values()
                    alle_zones_target.append(values)
                df_zones_target = pd.DataFrame(alle_zones_target)

                df_user_data = pd.concat([df_user_profile, df_zones_target], axis=1)

                df_user_data = df_user_data.rename(columns={"max_heart_rate": "alltime_max_heart_rate"})

                gewuenschte_spalten_user_data = [
                    "resting_heart_rate",
                    "weight",
                    "alltime_max_heart_rate",
                    "functional_threshold_power",
                    "threshold_heart_rate",
                ]
                df_user_data = df_user_data.reindex(columns=gewuenschte_spalten_user_data)

                
                # ------------------------------ #
                #  Dataframe der Records (FIT)   #
                # ------------------------------ #

                alle_records_fit = []

                for record in fitfile.get_messages("record"):  # durch jede Zeile iterieren, 1 pro Sekunde
                    values = record.get_values()  # values ist ein Dict mit allen Daten einer Sekunde
                    alle_records_fit.append(values)  # die Werte einer Sekunde in die Liste aller Einträge hinzufügen


                if not alle_records_fit: # es gibt leere Dateien (1KB) von Garmin Connect
                    print("leeres file")
                    anzahl_fehlerhafte_dateien += 1
                    continue
                
                df_records_fit = pd.DataFrame(alle_records_fit)  # Liste aller Einträge zu einem df machen

                df_records_fit["timestamp"] = (
                    df_records_fit["timestamp"].dt.tz_localize("UTC").dt.tz_convert("Europe/Zurich")
                )
                
                if "left_right_balance" in df_records_fit.columns:  # braucht if weil wenn Variable nicht vorhanden = Fehler
                    df_records_fit["balance_pct_rechts"] = df_records_fit["left_right_balance"].apply(
                        funktionen.decode_balance
                    )  # in left_right_balance sind die Werte als einzelne Bytes abgespeichert. Die Funktion decode_balance
                    # wandelt sie um in % der rechten Seite. Kompliziert...
                if "enhanced_speed" in df_records_fit.columns:  # enhanced_speed ist genauere Erfassung als speed (früher).
                    if "speed" in df_records_fit.columns:  # falls enhanced_speed und der alte Wert speed vorhanden sind (gibt Fehler weil später umbenannt und dann 2x speed)
                        df_records_fit = df_records_fit.drop(columns=["speed"])  # wenn beide da speed löschen
                    df_records_fit = df_records_fit.rename(columns={"enhanced_speed": "speed"})  # in speed umbenenen
                if "enhanced_altitude" in df_records_fit.columns:  # das gleiche wie bei speed. Höhe wurde früher anders gemessen, heute enhanced_altitude
                    if "altitude" in df_records_fit.columns:
                        df_records_fit = df_records_fit.drop(columns=["altitude"])
                    df_records_fit = df_records_fit.rename(columns={"enhanced_altitude": "altitude"})
                df_records_fit["file_type"] = "fit"
                df_records_fit["filename"] = filename
                # Aktivitäts ID für jeden Record dieselbe
                activity_id = re.sub(r"\D", "", str(df_records_fit["timestamp"][0]))[
                    :-4
                ]  # id=datum und uhrzeit des ersten record als string. r"\D" ersetzt alle nicht Zahlen durch "". [:-4] löscht die letzten vier Zahlen (Zeitzone)
                df_records_fit.insert(loc=0, column="activity_id", value=activity_id)
                df_records_fit = df_records_fit.rename(columns={"heart_rate": "puls"})

                gewuenschte_spalten_records = [  # in dieser Liste sind alle Spaltennamen, die in den df kommen sollen
                    "filename",
                    "activity_id",
                    "file_type",
                    "timestamp",
                    "position_lat",
                    "position_long",
                    "distance",
                    "speed",
                    "altitude",
                    "power",
                    "balance_pct_rechts",
                    "puls",
                    "cadence",
                    "temperature",
                ]
                df_records_fit = df_records_fit.reindex(
                    columns=gewuenschte_spalten_records
                )  # df mit nur den gewünschten Spalten. Ist eine nicht da (bspw. power), gibt es keinen Fehler sondern n.a.

                
                # ------------------------------------------ #
                #  Events zu den Records hinzufügen (FIT)    #
                # ------------------------------------------ #

                df_records_merged_fit = pd.DataFrame()
                alle_events = []

                
                for event in fitfile.get_messages("event"):
                    values = event.get_values()
                    alle_events.append(values)
                
                df_events = pd.DataFrame(alle_events)
                
                if df_events.empty: # es gibt wenige Dateien ohne events (bspw. Laufband 27.01.2026)
                    df_events["timestamp"] = df_records_fit["timestamp"][0]
                
                df_events["timestamp"] = pd.to_datetime(df_events["timestamp"], errors="coerce", utc=True)
                df_events["timestamp"] = pd.to_datetime(df_events["timestamp"], utc=True).dt.tz_convert("Europe/Zurich")
                gewuenschte_spalten_events = ["timestamp", "rider_position", "front_gear", "rear_gear"]
                df_events = df_events.reindex(columns=gewuenschte_spalten_events)

                # falls zwei events in der selben sekunde passieren (bspw. schalten und aufstehen) werden
                # die events auf die selbe zeile zusammengefasst sonst gibt es später timestamp duplikate.
                # .first() nimmt pro Timestamp den ersten nicht-leeren (non-NaN) Wert je Spalte – NaN-Werte
                # werden dabei übersprungen, nicht einfach die allererste Zeile komplett übernommen.
                # df_events = df_events.groupby("timestamp", as_index=False).first()

                df_records_merged_fit = pd.merge(df_records_fit, df_events, on="timestamp", how="left")
                df_records_merged_fit[["front_gear", "rear_gear", "rider_position"]] = df_records_merged_fit[
                    ["front_gear", "rear_gear", "rider_position"]
                ].ffill()
                df_records_merged_fit["rider_position"] = df_records_merged_fit["rider_position"].replace(
                    {"transition_to_standing": "standing", "transition_to_seated": "seated"}
                )

                # Koordinaten umrechnen (Garmin speichert die Koordinaten als  32-bit integer, diese durch 11930465 teilen gibt die Grad...)
                df_records_merged_fit["position_lat"] = df_records_merged_fit["position_lat"] / 11930465
                df_records_merged_fit["position_long"] = df_records_merged_fit["position_long"] / 11930465

                # ----------------------------- #
                #  Laps zu Records hinzufügen   #
                # ----------------------------- #

                alle_laps = []
                for lap in fitfile.get_messages("lap"):
                    values = (
                        lap.get_values()
                    )  # wenn im Training keine Lap ertellt wurde (im file gibt es kein "lap") wird hier nichts abgespeichert
                    alle_laps.append(values)

                if alle_laps:  # wenn im Training eine Lap erstellt wurde
                    df_laps = pd.DataFrame(alle_laps)
                    df_laps = df_laps.drop("timestamp", axis="columns")
                    
                    if ("message_index" not in df_laps) and len(df_laps) == 1:  # bspw. icTrainer haben keine Laps, gibt weiter unten beim umbenennen dieser Spalte einen Fehler sonst
                        df_laps["message_index"] = [1]

                    if ("message_index" not in df_laps) and len(df_laps) > 1:  # wenige Dateien haben zwar Runden, aber keinen message_index (evtl. wenn GPS Track bearbeitet wurde)
                        df_laps["message_index"] = list(range(len(df_laps)))
                    
                    df_laps["timestamp_start"] = df_laps["start_time"]
                    df_laps = df_laps.add_prefix("runden_")

                    if "runden_enhanced_avg_speed" in df_laps.columns:  # enhanced_speed ist genauere Erfassung als speed (früher).
                        if "runden_avg_speed" in df_laps.columns:  # falls enhanced_speed und der alte Wert speed vorhanden sind (gibt Fehler weil später umbenannt und dann 2x speed)
                            df_laps = df_laps.drop(columns=["runden_avg_speed"])  # wenn beide da speed löschen
                    if "runden_enhanced_max_speed" in df_laps.columns:  # enhanced_speed ist genauere Erfassung als speed (früher).
                        if "runden_max_speed" in df_laps.columns:  # falls enhanced_speed und der alte Wert speed vorhanden sind (gibt Fehler weil später umbenannt und dann 2x speed)
                            df_laps = df_laps.drop(columns=["runden_max_speed"])  # wenn beide da speed löschen

                    df_laps = df_laps.rename(columns={"runden_start_time": "timestamp", "runden_total_timer_time": "runden_dauer_netto", "runden_avg_heart_rate": "runden_avg_puls",
                                                    "runden_message_index": "lap", "runden_sport": "sport", "runden_sub_sport": "sub_sport", "runden_max_heart_rate": "runden_max_puls",
                                                    "runden_total_distance": "runden_distance", "runden_total_calories": "runden_calories", "runden_enhanced_avg_speed": "runden_avg_speed",
                                                    "runden_enhanced_max_speed": "runden_max_speed", "runden_total_elapsed_time": "runden_verstrichene_zeit"})

                    df_laps["timestamp"] = pd.to_datetime(df_laps["timestamp"], utc=True).dt.tz_convert("Europe/Zurich")
                    df_laps["timestamp"] = df_laps["timestamp"].dt.tz_convert("Europe/Zurich")
                    df_laps["lap"] += 1  # beginnt sonst mit 0

                    # Powerphase auseinander nehmen (sind pro Zelle vier Werte: Startwinkel, Endwinkel, Bogenlänge und Mittelpunkt der Power-Phase in Grad)
                    df_laps = funktionen.tupel_aufteilen(df_laps, "runden_avg_left_power_phase", ["runden_avg_left_power_phase_startwinkel", "runden_avg_left_power_phase_endwinkel", "runden_avg_left_power_phase_bogenlänge", "runden_avg_left_power_phase_mittelpunkt",],)
                    df_laps = funktionen.tupel_aufteilen(df_laps, "runden_avg_right_power_phase", ["runden_avg_right_power_phase_startwinkel", "runden_avg_right_power_phase_endwinkel", "runden_avg_right_power_phase_bogenlänge", "runden_avg_right_power_phase_mittelpunkt",],)
                    df_laps = funktionen.tupel_aufteilen(df_laps, "runden_avg_left_power_phase_peak", ["runden_avg_left_power_phase_startwinkel_peak", "runden_avg_left_power_phase_endwinkel_peak", "runden_avg_left_power_phase_bogenlänge_peak", "runden_avg_left_power_phase_mittelpunkt_peak",],)
                    df_laps = funktionen.tupel_aufteilen(df_laps, "runden_avg_right_power_phase_peak", ["runden_avg_right_power_phase_startwinkel_peak", "runden_avg_right_power_phase_endwinkel_peak", "runden_avg_right_power_phase_bogenlänge_peak", "runden_avg_right_power_phase_mittelpunkt_peak",],)

                    # TODO: start und end trennen in der if bedingung
                    # Koordinaten umrechnen (Garmin speichert die Koordinaten als  32-bit integer, diese durch 11930465 teilen gibt die Grad...)
                    if "runden_end_position_long" not in df_laps.columns:
                        df_laps["runden_end_position_long"] = None
                        df_laps["runden_end_position_lat"] = None
                        df_laps["runden_start_position_long"] = None
                        df_laps["runden_end_position_lat"] = None
                    else:
                        df_laps["runden_end_position_long"] = df_laps["runden_end_position_long"] / 11930465
                        df_laps["runden_end_position_lat"] = df_laps["runden_end_position_lat"] / 11930465
                        df_laps["runden_start_position_long"] = df_laps["runden_start_position_long"] / 11930465
                        df_laps["runden_start_position_lat"] = df_laps["runden_start_position_lat"] / 11930465


                    try:
                        df_laps["runden_avg_vam"] = df_laps["runden_avg_vam"] * 3600 # garmin speichert m/s ab
                    except: 
                        df_laps["runden_avg_vam"] = None

                    try:
                        gewuenschte_spalten_laps = [
                            "timestamp",
                            "runden_timestamp_start",
                            "runden_dauer_netto",
                            "runden_avg_cadence",
                            "runden_avg_puls",
                            "runden_avg_power",
                            "runden_avg_temperature",
                            "runden_avg_vam",
                            "runden_avg_speed",
                            "runden_max_speed",
                            "runden_intensity_factor",
                            "runden_left_right_balance",
                            "runden_max_cadence",
                            "runden_max_puls",
                            "runden_max_power",
                            "runden_max_temperature",
                            "lap",
                            "runden_normalized_power",
                            "sport",
                            "runden_stand_count",
                            "runden_start_position_lat",
                            "runden_start_position_long",
                            "sub_sport",
                            "runden_time_standing",
                            "runden_total_ascent",
                            "runden_calories",
                            "runden_total_cycles",
                            "runden_total_descent",
                            "runden_distance",
                            "runden_verstrichene_zeit",
                            "runden_total_work",
                            "runden_end_position_lat",
                            "runden_end_position_long",
                            "runden_intensity",
                        ]
                    except:
                        print(f"vermutlich intensity nicht gefunden bei {file}")
                        fehlerhafte_dateien.append(file)
                    
                    df_laps = df_laps.reindex(columns=gewuenschte_spalten_laps)

                    df_records_merged_fit = pd.merge(df_records_merged_fit, df_laps, on="timestamp", how="left")
                    df_records_merged_fit[gewuenschte_spalten_laps] = df_records_merged_fit[
                        gewuenschte_spalten_laps
                    ].ffill()
                    # lap als erste Spalte nach den records (nur zum testen im Excel damit es übersichtlicher ist)
                    col = df_records_merged_fit.pop("lap")  # lap aus dem df nehmen und in col abspeichern
                    position = (
                        len(gewuenschte_spalten_records) + len(gewuenschte_spalten_events) - 1
                    )  # hinter die records und events, - 1 weil Index in Excel eine zusätzliche Spalte ist                
                    df_records_merged_fit.insert(position, "lap", col)  # col an der Stelle 16 zum df hinzufügen


                numeric_cols = ["speed",
                                "altitude",
                                "puls",
                                "temperature",
                                "balance_pct_rechts",
                                "front_gear",
                                "rear_gear",
                                ]
                df_records_merged_fit[numeric_cols] = df_records_merged_fit[numeric_cols].apply(pd.to_numeric, errors="coerce")
                
                # die dfs in eine Liste speichern [df1, df2, df3, usw.]
                liste_der_record_dfs.append(df_records_merged_fit)

                # --------------------------------------- #
                #  Aufbereiten der Aktivitätsdaten (FIT)  #
                # --------------------------------------- #

                df_activities_merged_fit = pd.DataFrame()
                activities = []
                for s in fitfile.get_messages("session"):
                    values = s.get_values()
                    activities.append(values)
                df_activities = pd.DataFrame(activities)
                df_activities["activity_id"] = activity_id
                df_activities["file_type"] = "fit"
                df_activities["filename"] = filename
                df_activities["device"] = "tbd"
                df_activities["ftp"] = df_user_data["functional_threshold_power"]

                try:
                    df_activities["vi"] = df_activities["normalized_power"] / df_activities["avg_power"]
                except:
                    df_activities["vi"] = None

                df_activities["min_alt"] = "tbd"
                df_activities["max_alt"] = "tbd"

                df_activities = funktionen.tupel_aufteilen(df_activities, "avg_power_position", ["avg_power_seated", "avg_power_standing",],)
                df_activities = funktionen.tupel_aufteilen(df_activities, "max_power_position", ["max_power_seated", "max_power_standing",],)
                df_activities = funktionen.tupel_aufteilen(df_activities, "avg_cadence_position", ["avg_cadence_seated", "avg_cadence_standing",],)
                df_activities = funktionen.tupel_aufteilen(df_activities, "max_cadence_position", ["max_cadence_seated", "max_cadence_standing",],)

                df_activities["end_position_lat"] = df_records_fit["position_lat"].iloc[-1] / 11930465
                df_activities["end_position_long"] = df_records_fit["position_long"].iloc[-1] / 11930465
                df_activities["start_position_lat"] = df_laps["runden_start_position_lat"][0]
                df_activities["start_position_long"] = df_laps["runden_start_position_long"][0]

                try:
                    df_activities["avg_vam"] = df_activities["avg_vam"] * 3600 # garmin speichert m/s ab
                except:
                    df_activities["avg_vam"] = None

                if "enhanced_avg_speed" in df_activities.columns:  # enhanced_speed ist genauere Erfassung als speed (früher).
                    if "avg_speed" in df_activities.columns:  # falls enhanced_speed und der alte Wert speed vorhanden sind (gibt Fehler weil später umbenannt und dann 2x speed)
                        df_activities = df_activities.drop(columns=["avg_speed"])  # wenn beide da speed löschen
                if "enhanced_max_speed" in df_activities.columns:  # enhanced_speed ist genauere Erfassung als speed (früher).
                    if "max_speed" in df_activities.columns:  # falls enhanced_speed und der alte Wert speed vorhanden sind (gibt Fehler weil später umbenannt und dann 2x speed)
                        df_activities = df_activities.drop(columns=["max_speed"])  # wenn beide da speed löschen

                # Bearbeitete Daten haben oft keine aggregierten Werte, hier werden sie in diesem Fall aus den Records berechnet
                if "avg_heart_rate" in df_activities:
                    pass
                else:
                    df_activities["avg_heart_rate"] = df_records_fit["puls"].mean()
                    df_activities["max_heart_rate"] = df_records_fit["puls"].max()
                    try: # Rollentraining ohne Distanz
                        df_activities["enhanced_avg_speed"] = df_activities["total_distance"] / df_activities["total_timer_time"]
                        df_activities["enhanced_max_speed"] = df_records_fit["speed"].max()
                    except:
                        pass
                    df_activities["avg_power"] = df_records_fit["power"].mean()
                    df_activities["max_power"] = df_records_fit["power"].max()
                    df_activities["avg_cadence"] = df_records_fit["cadence"].mean()
                    df_activities["max_cadence"] = df_records_fit["cadence"].max()
                    df_activities["avg_temperature"] = df_records_fit["temperature"].mean()
                    df_activities["max_temperature"] = df_records_fit["temperature"].max()
                    df_activities["total_ascent"] = df_laps["runden_total_ascent"].sum()
                    df_activities["total_descent"] = df_laps["runden_total_descent"].sum()
                    df_activities["normalized_power"] = funktionen.normalised_power(df_records_fit)
                    df_activities["ftp"] = df_user_data["functional_threshold_power"]
                    df_activities["intensity_factor"] = df_activities["normalized_power"] / df_activities["ftp"]
                    df_activities["tss"] = df_activities["intensity_factor"] ** 2 * df_activities["total_timer_time"] / 3600 * 100
                    df_activities["total_work"] = df_activities["avg_power"] * df_activities["total_timer_time"] / 1000
                    df_activities["total_calories"] = df_activities["total_work"] / (4.184 * 0.23)
                    df_activities["vi"] = df_activities["normalized_power"] / df_activities["avg_power"]




                
                df_activities = df_activities.rename(columns={"total_elapsed_time": "verstrichene_zeit", "total_timer_time": "dauer",
                                                            "enhanced_avg_speed": "avg_speed", "enhanced_max_speed": "max_speed",
                                                            "avg_heart_rate": "avg_puls", "max_heart_rate": "max_puls", "functional_threshold_power": "ftp",
                                                            "training_stress_score": "tss", })
                
                gewuenschte_spalten_activity = [
                    "activity_id",
                    "filename",
                    "file_type",
                    "timestamp",
                    "start_position_lat",
                    "start_position_long",
                    "verstrichene_zeit",
                    "dauer",
                    "total_distance",
                    "total_cycles",
                    "end_position_lat",
                    "end_position_long",
                    "total_work",
                    "time_standing",
                    "avg_power_seated",
                    "avg_power_standing",
                    "max_power_seated",
                    "max_power_standing",
                    "avg_cadence_seated",
                    "avg_cadence_standing",
                    "max_cadence_seated",
                    "max_cadence_standing",
                    "avg_speed",
                    "max_speed",
                    "total_calories",
                    "avg_power",
                    "max_power",
                    "total_ascent",
                    "total_descent",
                    "num_laps",
                    "normalized_power",
                    "tss",
                    "intensity_factor",
                    "left_right_balance",
                    "ftp",
                    "stand_count",
                    "avg_vam",
                    "sport",
                    "sub_sport",
                    "avg_puls",
                    "max_puls",
                    "avg_cadence",
                    "max_cadence",
                    "total_training_effect",
                    "avg_temperature",
                    "max_temperature",
                    "total_anaerobic_training_effect",
                    "device",
                    "vi",
                    "min_alt",
                    "max_alt",
                ]

                df_activities = df_activities.reindex(columns=gewuenschte_spalten_activity)

                df_activities["timestamp"] = pd.to_datetime(df_activities["timestamp"], utc=True).dt.tz_convert(
                    "Europe/Zurich"
                )
                df_activities["timestamp"] = df_activities["timestamp"].dt.tz_convert("Europe/Zurich")
                
                liste_der_gesamtdaten_dfs.append(df_activities)


                anzahl_importe += 1
                print(f"Importiert: {anzahl_importe} (fit)")

        except Exception as e:
            traceback.print_exc()
            fehlerhafte_dateien.append(file)
            anzahl_fehlerhafte_dateien += 1


    if not liste_der_gesamtdaten_dfs:
        print("keine Daten zum Importieren")
        for datei in DATEN_DIR.iterdir():
            os.remove(datei)
        ende = time.perf_counter()
        print(f"Ende vom Skript: {ende - start:.4f} s")
        return


    # -------------------------------- #
    #  Zusammenführen aller Records    #
    # -------------------------------- #

    # axis=0 damit df untereinander zusammengefügt werden, ignore_index=True damit Index im neuen file 0 bis n ist und
    # nicht immer wieder bei 0 beginnt bei jedem neu hinzugefügten df

    df_alle_records = pd.concat(liste_der_record_dfs, axis=0, ignore_index=True)
    df_alle_records.insert(
        1, "activity_id", df_alle_records.pop("activity_id")
    )  # durch concat wird reihenfolge durcheinandergebracht, mit pop nimmt man die activity_id spalte raus und insert setzt sie an Index Position 0 wieder ein
    df_alle_records.insert(
        0, "filename", df_alle_records.pop("filename")
    )  # durch concat wird reihenfolge durcheinandergebracht, mit pop nimmt man die activity_id spalte raus und insert setzt sie an Index Position 0 wieder ein

    # Duplikate löschen, das geht einfacher laut Claude, aber ich verstehe es nicht. Meine selber erarbeitete Lösung (könnte Probleme machen wegen Index, aber scheint ok zu sein wenn man alles direkt nacheinander macht):
    anzahl_vor = df_alle_records["filename"].nunique()
    df2 = df_alle_records.drop_duplicates(subset="filename")  # df2 mit pro Training nur eine Zeile
    df2 = df2.sort_values("file_type")  # sortiert alphabetisch, so kommt fit vor tcx und fit wird behalten wenn Duplikate aus fit und tcx besteht
    df2["duplicate"] = df2["activity_id"].duplicated(keep="first")  # Spalte hinzufügen in der das zweite Training falls Duplikat markiert wird mit True
    duplikate = df2.loc[df2["duplicate"], "activity_id"]  # .loc[Zeile, Spalte] => df2["dupliccate"] ist bereits true/false, nimmt also alle Zeilen wenn "duplicate"==true aus der spalte "activity_id"
    df_alle_records["duplicates"] = df2["duplicate"]  # df_alle_records und df2 zusammenfügen
    df_alle_records["duplicates"] = df_alle_records["duplicates"].ffill()  # NaN mit True oder False ersetzen
    df_alle_records = df_alle_records[df_alle_records.duplicates == False]  # Duplikates Training löschen


    # Sportarten bereinigen
    sportarten_neu = {"running": "Laufen", "walking": "Laufen", "cycling": "Rad", "generic": "Anderes", "training": "Anderes", "training": "Anderes", "Other": "Anderes",
                    "Biking": "Rad", "Bike": "Rad"}


    # df_alle_records["sport"] = df_alle_records["sport"].replace(sportarten_neu)
    sub_sport = {"cardio_training": "indoor",
                "indoor_cycling": "indoor",
                "indoor_walking": "indoor",
                "virtual_activity": "indoor",
                "strength_training": "indoor",
                "treadmill": "indoor",
                "road": "outdoor",
                "mountain": "outdoor",
                "generic": "outdoor",
                }


    # df_alle_records["sub_sport"] = df_alle_records["sub_sport"].replace(sub_sport)
    # df_alle_records.loc[(df_alle_records["sub_sport"].isna()) & (df_alle_records["runden_start_position_lat"].notna()), "sub_sport"] = "outdoor"
    # df_alle_records.loc[(df_alle_records["sub_sport"].isna()) & (df_alle_records["runden_start_position_lat"].isna()), "sub_sport"] = "indoor"


    if duplikate.empty:
        print(f"Anzahl gelöschte Duplikate: {anzahl_vor - df_alle_records["filename"].nunique()}")
    else:
        print(f"Anzahl gelöschte Duplikate: {anzahl_vor - df_alle_records["filename"].nunique()} (id: {duplikate.to_string(index=False)})")
    print(f"Anzahl fehlerhafte Dateien: {anzahl_fehlerhafte_dateien} ({fehlerhafte_dateien})")
    print(f"Anzahl Trainings importiert: {df_alle_records["filename"].nunique()}")
    df_alle_records = df_alle_records.drop("duplicates", axis=1)  # Spalte mit True/False löschen


    # Excel-Export
    df_alle_records["timestamp"] = df_alle_records["timestamp"].dt.tz_localize(None)  # Zeitzone entfernen, sonst kann man df nicht zu excel exportieren
    df_alle_records["runden_timestamp_start"] = pd.to_datetime(df_alle_records["runden_timestamp_start"], utc=True)
    df_alle_records["runden_timestamp_start"] = df_alle_records["runden_timestamp_start"].dt.tz_localize(None)  # Zeitzone entfernen, sonst kann man df nicht zu excel exportieren
    # df_alle_records.to_excel("df_alle_records.xlsx")


    # ------------------------------------ #
    #  Zusammenführen aller Gesamtdaten    #
    # ------------------------------------ #

    # axis=0 damit df untereinander zusammengefügt werden, ignore_index=True damit Index im neuen file 0 bis n ist und
    # nicht immer wieder bei 0 beginnt bei jedem neu hinzugefügten df
    df_alle_gesamtdaten = pd.concat(liste_der_gesamtdaten_dfs, axis=0, ignore_index=True)

    # Duplikate löschen, das geht einfacher laut Claude, aber ich verstehe es nicht. Meine selber erarbeitete Lösung (könnte Probleme machen wegen Index, aber scheint ok zu sein wenn man alles direkt nacheinander macht):
    df2 = df_alle_gesamtdaten.drop_duplicates(subset="filename")  # df2 mit pro Training nur eine Zeile
    df2 = df2.sort_values("file_type")  # sortiert alphabetisch, so kommt fit vor tcx und fit wird behalten wenn Duplikate aus fit und tcx besteht
    df2["duplicate"] = df2["activity_id"].duplicated(keep="first")  # Spalte hinzufügen in der das zweite Training falls Duplikat markiert wird mit True
    duplikate = df2.loc[df2["duplicate"], "activity_id"]  # .loc[Zeile, Spalte] => df2["dupliccate"] ist bereits true/false, nimmt also alle Zeilen wenn "duplicate"==true aus der spalte "activity_id"
    df_alle_gesamtdaten["duplicates"] = df2["duplicate"]  # df_alle_gesamtdaten und df2 zusammenfügen
    df_alle_gesamtdaten["duplicates"] = df_alle_gesamtdaten["duplicates"].ffill()  # NaN mit True oder False ersetzen
    df_alle_gesamtdaten = df_alle_gesamtdaten[df_alle_gesamtdaten.duplicates == False]  # Duplikates Training löschen




    # Sportarten bereinigen
    df_alle_gesamtdaten["sport"] = df_alle_gesamtdaten["sport"].replace(sportarten_neu)
    # df_alle_gesamtdaten["sub_sport"] = df_alle_gesamtdaten["sub_sport"].replace(sub_sport)
    # df_alle_gesamtdaten.loc[(df_alle_gesamtdaten["sub_sport"].isna()) & (df_alle_gesamtdaten["start_position_lat"].notna()), "sub_sport"] = "outdoor"
    # df_alle_gesamtdaten.loc[(df_alle_gesamtdaten["sub_sport"].isna()) & (df_alle_gesamtdaten["start_position_lat"].isna()), "sub_sport"] = "indoor"



    # Excel-Export
    df_alle_gesamtdaten["timestamp"] = df_alle_gesamtdaten["timestamp"].dt.tz_localize(None)  # Zeitzone entfernen, sonst kann man df nicht zu excel exportieren
    # df_alle_gesamtdaten.to_excel("df_alle_gesamtdaten.xlsx")

    # ------------------------------------ #
    #  Dataframe in Datenbank abspeichern  #
    # ------------------------------------ #

    # Dataframe als Tabelle "records" in Datenbank 8zu der eine Verbindung aufgebaut wurde) abspeichern
    df_alle_records.to_sql("records", connection, if_exists="append", index=False)
    df_alle_gesamtdaten.to_sql("activities", connection, if_exists="append", index=False)


    # cursor = connection.cursor()


    # connection.close()


    # # ----------------------------------------- #
    # #  Löschen der heruntergeladenen Dateien    #
    # # ----------------------------------------- #


    for datei in DATEN_DIR.iterdir():
        os.remove(datei)


    ende = time.perf_counter()
    print(f"Laden der Dateien in die Datenbank: {ende - start:.4f} s")

# daten_to_db()