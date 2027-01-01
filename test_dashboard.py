import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
# import download_activities
# import fit_to_df
import datetime
import eigene_karte
import folium
from streamlit_folium import st_folium



connection = sqlite3.connect('project27.db')

df = pd.read_sql_query("SELECT * from activities", connection)


df_1 = pd.DataFrame()


# if st.button("Synchronisieren"):
#     download_activities.sync()
#     fit_to_df.daten_to_db()
#     st.cache_data.clear()
#     st.cache_resource.clear()
#     st.rerun()
# datum = connection.execute("SELECT last_sync FROM dashboard_werte")
# datum = datum.fetchone()[0]
# st.caption(f"letzte Synchronisation mit Garmin Connect um {datum}")


st.title("Hallo Momo")
hallo = st.empty()

jahr = st.radio(
    "Wähle ein Jahr",
    ["2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027"],
    index= 7, # Position 7 der Liste, also 2027
    horizontal=True
)

hallo.write(f"Hier warst du überall im Jahr {jahr}:")


karte = eigene_karte.karte_erstellen(jahr)
st.iframe(karte, height=500)


# sudo systemctl restart garmin-dashboard
# streamlit run test_dashboard.py