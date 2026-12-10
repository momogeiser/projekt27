import streamlit as st
import pandas as pd
import numpy as np
import sqlite3



connection = sqlite3.connect('project27.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert

df = pd.read_sql_query("SELECT * from activities", connection)

df["timestamp"] = pd.to_datetime(df["timestamp"])
maske = df["timestamp"].between("2026-01-01", "2027-01-01", inclusive='left')


trainingszeit = round(df.loc[maske, "total_timer_time"].sum() / 3600)




st.title(":rainbow[Hallo Momo]")

option = st.selectbox(
    "Jahr",
    ("2025", "2026"),
)


st.markdown(
    f""" 
    **Das war dein sportliches Jahr {option}**
    
    Du hast {trainingszeit}h trainiert!

    """
)

if st.button("Top!"):
    st.balloons()



