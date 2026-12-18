"""Evalúa el chatbot con preguntas de respuesta conocida (verdad calculada con pandas).
Uso (con ANTHROPIC_API_KEY en .env):  python scripts/evaluar_chat.py
Cada caso pasa si la respuesta contiene TODAS las cifras esperadas (con o sin separador de miles)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import data, ai

R = data.resumen()
D = {d["dia"]: d for d in data.diario()}
mejor = max(D.values(), key=lambda d: d["promedio"])
caida = data.caidas(15, 1)[0]
v = data.valor_en("2026-02-05 15:00")

CASOS = [
    ("¿Cuál fue el día con más tiendas visibles en promedio?", ["6 de febrero", mejor["promedio"]]),
    ("¿Cuál fue el máximo de tiendas visibles y cuándo?", [R["maximo"]]),
    ("¿Cuál fue el promedio general de tiendas visibles?", [R["promedio"]]),
    ("¿Cuántas tiendas visibles había el 5 de febrero a las 3 pm?", [v["tiendas_visibles"]]),
    ("¿Qué pasó el 10 de febrero hacia las 3:30 pm?", ["59"]),
    ("¿Cuál fue el pico del 4 de febrero?", [D["2026-02-04"]["maximo"]]),
    ("¿Cuál fue el pico del 8 de febrero?", [D["2026-02-08"]["maximo"]]),
    ("¿Hay datos por ciudad o por tienda?", ["no"]),
]

def contiene(txt, esperado):
    if esperado is None: return True
    t = txt.lower().replace(".", "").replace(",", "")
    return str(esperado).lower().replace(".", "").replace(",", "") in t

ok = 0
for q, esp in CASOS:
    r, _ = ai.responder([{"role": "user", "content": q}])
    paso = all(contiene(r, e) for e in esp)
    ok += paso
    print(("✅" if paso else "❌"), q, "→", r.replace("\n", " ")[:110])
print(f"\nAciertos: {ok}/{len(CASOS)}")
