import pandas as pd
import sqlite3


connection = sqlite3.connect('project27.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert
# connection.execute("CREATE TABLE dashboard_werte(last_sync)")





# datum = connection.execute("SELECT last_sync FROM dashboard_werte")


# print(datum.fetchone()[0])

# connection.execute("ALTER TABLE activities DROP COLUMN file_number")


connection.commit()

# df = pd.read_sql_query("SELECT * from records", connection)

# df["Wohnort"] = ["Bern", "Thun", "Basel"]



# df = pd.DataFrame({'Name' : ['Mika'], "Alter" : [22], "Wohnort" : ["Basel"]})

# df.to_sql('user', connection, if_exists="append", index=False)





connection.close()


