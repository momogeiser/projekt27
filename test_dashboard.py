import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
import download_activities
import fit_to_df
import datetime
import eigene_karte
import folium
from streamlit_folium import st_folium



connection = sqlite3.connect('project27.db')

df = pd.read_sql_query("SELECT * from activities", connection)


maske = df["sport"].isin(["Rad", "Laufen", "Anderes"])
df_stunden = df.loc[maske][["timestamp", "dauer", "sport"]]
df_stunden["stunden"] = df_stunden["dauer"] / 3600


df_stunden["maske"] =  df_stunden["timestamp"] < "2025-12-31"
df_1 = pd.DataFrame()


if st.button("Synchronisieren"):
    download_activities.sync()
    fit_to_df.daten_to_db()
    st.cache_data.clear()
    st.cache_resource.clear()
    st.rerun()
datum = connection.execute("SELECT last_sync FROM dashboard_werte")
datum = datum.fetchone()[0]
st.caption(f"letzte Synchronisation mit Garmin Connect um {datum}")

 
st.title("Hallo Momo")
hallo = st.empty()

jahr = st.radio(
    "Wähle ein Jahr",
    ["2025", "2026"],
    index= 1, # Position 1 der Liste, also 2026
    horizontal=True
)

hallo.write(f"Hier warst du überall im Jahr {jahr}:")


karte = eigene_karte.karte_erstellen(jahr)
st.iframe(karte, height=500)



# streamlit run test_dashboard.py