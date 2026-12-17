import pandas as pd
import geopandas as gpd





#----------------------#
#   Dataframes laden   #
#----------------------#


gemeinden = gpd.read_file("swissBOUNDARIES3D_1_5_LV95_LN02.gpkg", # in der .gpkg sind alle Dateien der Karte, ähnlich einer Exceldatei
                          layer="tlm_hoheitsgebiet") # der Layer ist wie eine Tabellenblatt in Excel, dieses hier bbeihaltet die Gemeindegrenzen und Daten dazu (andere in der Datei enthaltene Layer Kanton oder Bezirksdaten usw.)

kantone = gpd.read_file("swissBOUNDARIES3D_1_5_LV95_LN02.gpkg",
                          layer="tlm_kantonsgebiet") # Layer mit Kantonsgrenzen

see = gpd.read_file("swissTLMRegio_Product_LV95.gpkg",
                          layer="tlmregio_hydrography_lake") # Layer mit Seefläche 

gemeinden = gemeinden.set_index("name") # Gemeindenamen als Index
gemeinden = gemeinden[gemeinden["bfs_nummer"] != 2391] # Staatswald Galm löschen, ist Kantonsgebiet und erscheint nun grau (wie zwei gemeinnschaftliche Gebiete ("Kommunanzen") im Tessin)
gemeinden = gemeinden[gemeinden["kantonsnummer"].notna()] # Liechtenstein löschen, Gemeinden aus Liechtenstein haben keine Kantonsnnummer sondern NaN


#-------------------------------------#
#   Gewässer einfügen / korrigieren   #
#-------------------------------------#

# Da die See aus einer anderen Datei kommt überschneide sich Seeflächen aus den beiden Dateien etwas, wird hier korrigeirt:
umriss = gemeinden.geometry.union_all() # Mit .union_all() werden alle Polygone zu einem zusammengefasst (hier die Schweizer Landesgrenze), braucht man um später ausländische Seen zu löschen oder ausländische Teile der Seen (bspw. Bodensee)
kantonsseen = gemeinden[gemeinden["objektart"] == "Kantonsgebiet"] # GeoDataFrame nur mit Kantonsgebieten (Gewässer, Wälder usw.)
gemeinden = gemeinden[gemeinden["objektart"] == "Gemeindegebiet"] # GeoDataFrame nur mit Gemeindegebieten
see = gpd.clip(see, umriss) # beschneidet die erste Datei mit den Daten der zweiten => See Datei nur noch innerhalb der Schweizer Grenze
see = pd.concat( # pd.concat: Klebt die beiden Tabellen untereinander. Jetzt stehen alle Wasserflächen in einer Tabelle.
                    [see[["geometry"]], # see[["geometry"]]: Doppelte eckige Klammern liefern eine Tabelle mit nur der Geometriespalte. Beide Tabellen haben sonst verschiedene Spalten, darum nimmt man nur die gemeinsame.
                    kantonsseen[["geometry"]]])


#----------------------#
#   Dateien ertellen   #
#----------------------#

gemeinden.to_file('gemeinden_see.gpkg', driver='GPKG', layer='gemeinden')
see.to_file('gemeinden_see.gpkg', driver='GPKG', layer='see')