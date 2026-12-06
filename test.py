import pandas as pd
import sqlite3


connection = sqlite3.connect('records.db') # Datenbank wird neu ertellt wenn sie nicht schon existiert



df = pd.read_sql_query("SELECT * from records", connection)

# df["Wohnort"] = ["Bern", "Thun", "Basel"]



# df = pd.DataFrame({'Name' : ['Mika'], "Alter" : [22], "Wohnort" : ["Basel"]})

# df.to_sql('user', connection, if_exists="append", index=False)

print(df)



connection.close()


