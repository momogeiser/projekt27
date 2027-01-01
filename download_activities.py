###################################
# Aktivitäten herunterladen       #
###################################


import datetime  # für alles was mit Datum zusammenhängt
from io import BytesIO  # speichert Bytes im RAM, wird als Dateien angesehen
import zipfile  # für Zipfile öffnen/entpacken
from login import einloggen  # eigene Funktion aus login.py
import os  # Bibliothek für Sachen die mit Betriebssystem zu tun haben (Datei in Ordner löschen usw.)
from garminconnect import Garmin  # Bibliothek mit vielen Methoden für GarminConnect
from pathlib import Path  # für
import time
import sqlite3
import datetime



# Automatischer Pfad damit es auf Mac und PC geht
BASE_DIR = Path(__file__).parent  # Ordner, in dem das Skript liegt
DATEN_DIR = BASE_DIR / "Daten"  # Unterordner "Daten"



def sync():

    start = time.perf_counter()  # zum Messen wie lange das Skript dauert

    client = einloggen()  # Login bei Garmin Connect mit meinen Zugangsdaten aus .env

    # Ab Wann Dateien geladen werden sollen
    activity_start_date = (datetime.datetime.today() - datetime.timedelta(days=7)).date()
    # activity_start_date = datetime.date(2027, 1, 1)
    activity_end_date = datetime.date(2020, 12, 31)

    # Aktivitäten herunterladen (Aktivitäten als Liste, in der Liste die jeweilige Aktivität als Dictionary),
    # nur Übersichtsdaten der Aktivität

    # startdatum = datetime.date(2025, 1, 1)
    # enddatum = datetime.date(2025, 12, 31)
    # activities = client.get_activities_by_date(
    #     startdatum.isoformat(), enddatum.isoformat()
    # )  # None = heute , str(datetime.date.today() wäre auch möglich

    activities = client.get_activities_by_date(
        activity_start_date.isoformat(), None
    )  # None = heute , str(datetime.date.today()) wäre auch möglich


    # für Duplikatskontrolle, Liste mit allen Dateien
    vorhanden = os.listdir(DATEN_DIR)
    # Liste mit den IDs (nicht strip('_ACTIVITY.fit') verwenden, strip löscht
    # alle entsprechenden Zeichen), bspw. strip(_ACTIVITY1.fit) löscht auch alle 1 aus der ID
    vorhanden_id = {Path(s).stem.removesuffix("_ACTIVITY") for s in vorhanden}

    for activity in activities:  # loop durch alle Aktivitäten aus der Liste activities
        activity_id = str(activity["activityId"])  # ID wird von int zu String umgewandelt
        if activity_id not in vorhanden_id:  # nur wenn ID noch nicht vorhanden ist (Duplikatskontrolle)
            try:
                data = client.download_activity(  # data ist von Typ bytes
                    activity_id,
                    dl_fmt=Garmin.ActivityDownloadFormat.ORIGINAL,  # ID als String, ORIGINAL für .fit
                )
                # zipfile.ZipFile ist eine Klasse (ein Werkzeug) die mit Zip Dateien umgehen kann / data ist Bytes Objekt,
                # das so nicht gelesen werden kann. BytesIO() ist eine Funktion, die eine normale Datei vortäuscht damit sie entpackt werden kann
                # Logik von with ... as zf: die Bytes Datei aus dem Zip-File wird als Variable zf gespeichert
                with zipfile.ZipFile(BytesIO(data)) as zf:
                    # namelist ist eine Methode aus zipfile Paket, hier wird Namen des Zip Inhalts als Liste gespeichert
                    name_im_zip = zf.namelist()[0]  # [0] da bei Garmin immer nur eine Datei im Zip
                    zf.extract(  # extract ist eine Methode aus zipfile die Zip-Files auspackt
                        name_im_zip,
                        path=DATEN_DIR,
                    )
            except Exception as e:
                print(f"Fehler bei: {activity_id}")
                print(e)
    
    ende = time.perf_counter()
    print(f"Herunterladen der Daten von Garmin Connect: {ende - start:.4f} s")
    sync_date = datetime.datetime.today().strftime("%H:%M:%S (%d. %B %Y)")
    connection = sqlite3.connect('project27.db')
    connection.execute('''UPDATE dashboard_werte SET last_sync = ?''', (sync_date,))
    connection.commit()
    connection.close()

# sync()
