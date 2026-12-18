"""Cómo se construyó data/availability.csv a partir de los ~200 CSV originales.
Cada CSV original trae UNA fila (metric = synthetic_monitoring_visible_stores) y una columna
por cada marca de tiempo (cada 10 s). Aquí: se pasa de formato ancho a largo, se unen
todos los archivos, se quitan duplicados (los archivos se traslapan) y se ordena por tiempo.
Las horas están en hora de Colombia (GMT-5). Uso: python scripts/prepare_data.py carpeta_csv"""
import glob, re, sys
import pandas as pd

filas = []
for f in glob.glob(f"{sys.argv[1]}/*.csv"):
    d = pd.read_csv(f)
    for c in d.columns[4:]:                      # las 4 primeras columnas son metadatos
        filas.append((c, d.iloc[0][c]))
df = pd.DataFrame(filas, columns=["ts", "visible_stores"])
df["ts"] = pd.to_datetime(df.ts.str.extract(r"(\w{3} \w{3} \d+ \d{4} \d\d:\d\d:\d\d)")[0],
                          format="%a %b %d %Y %H:%M:%S")
df["visible_stores"] = pd.to_numeric(df.visible_stores, errors="coerce")
df = df.dropna().drop_duplicates("ts").sort_values("ts")
df.to_csv("data/availability.csv", index=False)
