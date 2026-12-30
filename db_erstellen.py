
import pandas as pd
import sqlite3


connection = sqlite3.connect('project27.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert
connection.execute("CREATE TABLE IF NOT EXISTS dashboard_werte(last_sync)")
connection.execute("CREATE TABLE IF NOT EXISTS records(filename)")
connection.execute("CREATE TABLE IF NOT EXISTS activities(filename)")


connection.execute(""" INSERT INTO dashboard_werte VALUES('01.01.2000') """)


connection.commit()
connection.close()


