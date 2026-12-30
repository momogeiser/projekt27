import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
import download_activities
import fit_to_df
import datetime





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
    st.rerun()
datum = connection.execute("SELECT last_sync FROM dashboard_werte")
datum = datum.fetchone()[0]
st.caption(f"letzte Synchronisation mit Garmin Connect um {datum}")

 
st.title("Hallo Momo")
st.write("So viele Stunden hast du pro Sportart trainiert:")

with st.container(horizontal=True, wrap=False):
    cb_vor = st.checkbox("bis 2025")
    cb_nach = st.checkbox("ab 2026")


if not cb_vor and not cb_nach:
    st.warning("bitte wähle einen Zeitraum")
elif cb_vor and cb_nach:
    df_1 = df_stunden[["sport", "stunden"]]
elif cb_nach and not cb_vor:
    df_1 = df_stunden.loc[df_stunden["maske"]==False][["sport", "stunden"]]
elif cb_vor and not cb_nach:
    df_1 = df_stunden.loc[df_stunden["maske"]==True][["sport", "stunden"]]

if cb_vor or cb_nach:
    st.bar_chart(df_1, x="sport", y="stunden")
    st.write(df_1["stunden"].sum().round())



# streamlit run test_dashboard.py