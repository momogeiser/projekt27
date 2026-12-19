import numpy as np
import pandas as pd


def erstes_nicht_none(*werte):
    for w in werte:
        if w is not None:
            return w
    return None


def decode_balance(rohwert):
    if rohwert is None or not isinstance(rohwert, (int, float)):
        return None  # z.B. bei "right" ohne Zahl -> ungültig
    if rohwert >= 128:
        rechts = rohwert - 128
        return rechts  # % rechts, links = 100 - rechts
    else:
        links = rohwert
        return 100 - links  # falls das Bit NICHT gesetzt ist (selten bei Garmin)


# def value_by_laps(records, laps, value):
#     runden_dauer = [round(float(x)) for x in laps["runden_dauer_netto"]]  # x ist string, mann muss zuerst float machen
#     # weil x nachkommastellen hat und man es nicht direkt int machen kann. round ohne Kommastelle macht automatisch int

#     value = np.array(records[value])  # alle "Value" records der ganzen fahrt
#     runden_dauer_kum = np.cumsum(
#         runden_dauer
#     )  # Dauer der Runden kummulieren so hat man die Startzeit der Runde (Start Aktivität = Sekunde 0) bspw. [230, 600, 4230, 9803 usw.]
#     start = np.insert(runden_dauer_kum, 0, 0)  # im Array runden_dauer_kum an Stelle 0 eine 0 einsetzen
#     ende = runden_dauer_kum
#     ergebnis = list(zip(start, ende))  # [(Start Runde 1, Ende Runde 1), (Start Runde 2, Ende Runde 2) usw.]

#     value_all_lap = []
#     for i in range(len(ergebnis)):  # iteriert durch alle laps bspw. range(0, 5)
#         value_lap = []
#         for j in range(
#             ergebnis[i][0], ergebnis[i][1]
#         ):  # iteriert durch die indizes der spezifischen lap, bspw. range(600, 4230)
#             value_lap.append(value[j])  # speicher den jeweiligen Watt Wert in der Runden liste
#         value_all_lap.append(value_lap)  # fügt alle Rundenlisten zu einer Liste zusammen
#     return value_all_lap


def value_by_laps(records, laps, value):

    value_all_lap = []
    for j in range(len(laps)):
        if j < len(laps) - 1:
            start = laps["runden_timestamp_start"].iloc[j]
            ende = laps["runden_timestamp_start"].iloc[j + 1]
            value_lap = []
            for i in range(len(records[value])):
                if records["timestamp"].iloc[i] >= start and records["timestamp"].iloc[i] < ende:
                    value_lap.append(records[value].iloc[i])
            value_all_lap.append(value_lap)
        else:  # letzte Runde
            start = laps["runden_timestamp_start"].iloc[j]
            ende = records["timestamp"].iloc[-1]
            value_lap = []
            for i in range(len(records[value])):
                if records["timestamp"].iloc[i] >= start and records["timestamp"].iloc[i] <= ende:
                    value_lap.append(records[value].iloc[i])
            value_all_lap.append(value_lap)
    return value_all_lap


def normalised_power(records, laps=None):
    if laps is None:
        pwr = np.array(records["power"])  # alle Power records der ganzen fahrt
        last30 = []
        for i in range(len(pwr)):
            if i >= 30:
                last30.append(
                    float(pwr[i - 30 : i].mean()) ** 4
                )  # pwr ist ein Array mit allen Watt Records, wird weiter oben bei den Runden erstellt
        if len(last30) > 0 and not np.isnan(last30).all():
            pwr_np = np.nanmean(last30) ** (1 / 4)
        else:
            pwr_np = np.nan  # keine Wattdaten
        return pwr_np
        
    else:
        pwr_all_lap = value_by_laps(records, laps, "power")
        pwr_np_lap = []
        for i in range(len(pwr_all_lap)):  # loop durch alle Runden
            last_30_lap = []
            if len(pwr_all_lap[i]) >= 30:  # nur für Runden 30s und länger
                for j in range(len(pwr_all_lap[i])):  # loop durch alle Wattwerte dieser Runde
                    if j >= 30:  # die ersten 29s ignorieren
                        last_30_lap.append(
                            float(np.mean(pwr_all_lap[i][j - 30 : j])) ** 4
                        )  # 30s Durchschnitte hoch 4 und in einer Liste abspeichern
            if len(last_30_lap) > 0 and not np.isnan(last_30_lap).all():
                pwr_np_lap.append(
                    float(np.nanmean(last_30_lap) ** (1 / 4))
                )  # die vierte Wurzel der jeweiligen Durchschnittswerte als Zahl in einer Liste abspeichern
            else:
                pwr_np_lap.append(np.nan)

        return pwr_np_lap


# benötigt man für Power Phase, dort hat es vier Werte in einer Zelle: (351.562505493164	196.875003076172	203.906253186035	94.218751472168), sqlite3 kann damit nicht umgehen
def tupel_aufteilen(df, spalte, neue_namen):
    # df = df in dem die Tupel ist
    # spalte = Name der Spalte in der die Tupel stehen
    # neue_namen = Liste mit den Namen der neuen Spalten bspw. ["Name 1", "Name 2", "Name 3", "Name 4"]

    leer = (np.nan,) * len(neue_namen) # "leer" ist der Ersatz für Runden, in denen keine Daten vorhanden sind.
    # (np.nan,) = ein Tupel mit genau einem nan Element. Das Komma ist wichtig, ohne Komma wäre es nur np.nan in Klammern, kein Tupel.
    # len(neue_namen) = Anzahl der Namen, bei dir 4.
    # Tupel * 4 = das Tupel wird vervierfacht: (nan, nan, nan, nan).
    
    if spalte not in df.columns:
        # df.columns = alle Spaltennamen des DataFrames (pd.Index-Objekt)
        # wenn nicht im df enthalten weil kein Sensor oder andere Sportart

        neu = pd.DataFrame(
            [leer] * len(df), columns=neue_namen, index=df.index
        )
        # wenn auf df_laps angewandt wie hier bedeutet len(df) = Anzahl Runden bzw Anzahl Zeilen im Dataframe. Ergebnis: eine Liste mit einem NaN-Tupel pro Runde.
        # columns=neue_namen = jedes Tupel-Element wird eine Spalte mit diesem Namen.
        # index=df.index = die neue Tabelle bekommt dieselben Zeilenlabels wie df, damit beim Zusammenfügen jede Zeile zur richtigen Runde passt.

        return df.join(neu)
        # df.join(neu) hängt die neuen Spalten rechts an df an. Es richtet
        # sich dabei am Index aus (gleiche Labels = gleiche Zeile).
        # return = Funktion beenden und dieses Ergebnis zurückgeben.
        # Alles weiter unten wird in diesem Fall nicht mehr ausgeführt.

    werte = [
        t if isinstance(t, (tuple, list, np.ndarray)) else leer
        for t in df[spalte]
    ]
    # Das ist eine List Comprehension: eine Schleife in einer Zeile,
    # die eine neue Liste baut.
    # "for t in df[spalte]" = gehe Zelle für Zelle durch die Spalte,
    #                         die aktuelle Zelle heißt t.
    # "isinstance(t, (...))" = prüft, ob t ein Tupel, eine Liste oder
    #                          ein NumPy-Array ist.
    # "t if ... else leer" = ist es eins davon, nimm t unverändert.
    #                        Sonst (z.B. NaN oder None) nimm das NaN-Tupel.
    # Ergebnis: eine Liste, in der JEDER Eintrag ein Tupel gleicher Länge ist.

    neu = pd.DataFrame(werte, columns=neue_namen, index=df.index)
    # Aus der Liste der Tupel wird eine Tabelle: jedes Tupel wird eine
    # Zeile, jede Position im Tupel eine Spalte.
    # columns=neue_namen vergibt die Spaltennamen.
    # index=df.index sorgt dafür, dass die Zeilen später richtig
    # zugeordnet werden.

    return df.drop(columns=spalte).join(neu)
    # df.drop(columns=spalte) = entfernt die alte Tupel-Spalte. Das ist
    #     wichtig, weil SQLite keine Tupel speichern kann (dein Fehler
    #     "type 'tuple' is not supported").
    #     Es verändert df nicht, sondern gibt eine Kopie ohne die Spalte
    #     zurück.
    # .join(neu) = hängt an diese Kopie die neuen Spalten an.
    # return = gibt das fertige DataFrame an den Aufrufer zurück.

