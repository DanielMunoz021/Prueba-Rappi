"""Capa de datos: carga el CSV una vez y expone funciones de análisis con pandas.
Las usan tanto los endpoints del dashboard como las herramientas del chatbot,
así los números del chat y de las gráficas SIEMPRE coinciden."""
from pathlib import Path
import pandas as pd

RUTA = Path(__file__).resolve().parent.parent / "data" / "availability.csv"
df = pd.read_csv(RUTA, parse_dates=["ts"]).set_index("ts").sort_index()
S = df["visible_stores"]


def _ts(x):
    return None if x is None else str(x)[:19]


def resumen():
    return {
        "metrica": "synthetic_monitoring_visible_stores (tiendas visibles/online)",
        "desde": _ts(S.index.min()), "hasta": _ts(S.index.max()),
        "puntos": int(len(S)), "frecuencia": "cada 10 segundos",
        "promedio": round(float(S.mean())), "minimo": int(S.min()), "maximo": int(S.max()),
        "momento_maximo": _ts(S.idxmax()), "ultimo_valor": int(S.iloc[-1]),
        "zona_horaria": "Colombia (GMT-5)",
    }


def serie(inicio=None, fin=None, resolucion="1h"):
    x = S
    if inicio: x = x[x.index >= pd.Timestamp(inicio)]
    if fin: x = x[x.index <= pd.Timestamp(fin) + pd.Timedelta(days=1)]
    r = x.resample(resolucion).mean().dropna()
    return {"ts": [_ts(i) for i in r.index], "v": [round(float(v)) for v in r.values]}


def diario():
    g = S.groupby(S.index.date)
    out = []
    for dia, x in g:
        out.append({"dia": str(dia), "promedio": round(float(x.mean())), "maximo": int(x.max()),
                    "hora_pico": _ts(x.idxmax())[11:16], "minimo": int(x.min()),
                    "mediciones": int(len(x))})
    return out


def perfil_horario(dia=None):
    x = S if not dia else S[S.index.date == pd.Timestamp(dia).date()]
    g = x.groupby(x.index.hour).mean()
    return [{"hora": int(h), "promedio": round(float(v))} for h, v in g.items()]


def caidas(min_pct=30, limite=10, ventana="10min"):
    """Caídas bruscas: compara el promedio de cada ventana con la anterior."""
    # Sin dropna: los huecos (madrugada sin mediciones) quedan como NaN y NO se comparan,
    # así evitamos "caídas" falsas entre el cierre de una noche y la apertura del día siguiente.
    r = S.resample(ventana).mean()
    cambio = r.pct_change(fill_method=None) * 100
    # Se ignoran los bordes de la captura (antes de las 7:00 y después de las 23:50), donde la
    # serie empieza/termina y los valores caen a ~0 por el corte de medición, no por un incidente.
    horas = r.index.hour
    malos = cambio[(cambio <= -abs(min_pct)) & (r.shift(1) > 100000) & (horas >= 7) & (r.index.time < pd.Timestamp('23:50').time())].sort_values()
    return [{"momento": _ts(i), "caida_pct": round(float(c), 1),
             "antes": round(float(r.shift(1)[i])), "despues": round(float(r[i]))}
            for i, c in malos.head(limite).items()]


def valor_en(momento):
    t = pd.Timestamp(momento)
    i = S.index.get_indexer([t], method="nearest")[0]
    return {"momento_real": _ts(S.index[i]), "tiendas_visibles": int(S.iloc[i])}


def comparar_dias(a, b):
    da = [d for d in diario() if d["dia"] == a]; db = [d for d in diario() if d["dia"] == b]
    return {"a": da[0] if da else "sin datos", "b": db[0] if db else "sin datos"}


def dia_detalle(dia):
    d = [x for x in diario() if x["dia"] == dia]
    return d[0] if d else {"error": f"No hay datos para {dia}. Rango: {_ts(S.index.min())[:10]} a {_ts(S.index.max())[:10]}"}


def ranking_dias(por="promedio", limite=3, mayor=True):
    d = sorted(diario(), key=lambda x: x[por], reverse=mayor)
    return d[:limite]
