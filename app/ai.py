"""Chatbot semántico con TOOL USE (llamada a herramientas).
Idea: el modelo NO recibe los 67.000 datos (caro, lento y propenso a inventar).
Recibe una descripción de los datos y un conjunto de funciones. El modelo decide cuál
llamar, nosotros la ejecutamos con pandas (cálculo exacto) y él redacta la respuesta.
Si no hay API key o falla, se usa un respaldo por reglas para que la demo no se caiga."""
import json, os, re
from dotenv import load_dotenv
from app import data

load_dotenv()
MODELO = os.getenv("MODEL", "claude-sonnet-5-5")

SISTEMA = """Eres un asistente de análisis de datos de disponibilidad de tiendas de Rappi.
Los datos son una serie de tiempo de la métrica synthetic_monitoring_visible_stores
(cantidad de tiendas visibles/online), medida cada 10 segundos, del 1 al 11 de febrero de 2026,
en hora de Colombia. Hay un ciclo diario: sube desde la mañana, pico a media tarde, baja de noche;
de madrugada no hay mediciones.
REGLAS: responde SIEMPRE en español, de forma breve. Usa las herramientas para obtener cifras;
nunca inventes números. Si piden algo fuera de los datos, dilo. Cita fechas y horas concretas."""

HERRAMIENTAS = [
    {"name": "resumen_general", "description": "Resumen global: rango de fechas, promedio, mínimo, máximo y momento del máximo.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "estadisticas_dia", "description": "Promedio, máximo, hora pico y mínimo de un día (YYYY-MM-DD).",
     "input_schema": {"type": "object", "properties": {"dia": {"type": "string"}}, "required": ["dia"]}},
    {"name": "ranking_dias", "description": "Ranking de días por 'promedio', 'maximo' o 'minimo'. mayor=false para los más bajos.",
     "input_schema": {"type": "object", "properties": {"por": {"type": "string", "enum": ["promedio", "maximo", "minimo"]},
                      "limite": {"type": "integer"}, "mayor": {"type": "boolean"}}, "required": ["por"]}},
    {"name": "comparar_dias", "description": "Compara dos días (YYYY-MM-DD).",
     "input_schema": {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "string"}}, "required": ["a", "b"]}},
    {"name": "valor_en_momento", "description": "Tiendas visibles en un instante (YYYY-MM-DD HH:MM).",
     "input_schema": {"type": "object", "properties": {"momento": {"type": "string"}}, "required": ["momento"]}},
    {"name": "perfil_por_hora", "description": "Promedio por hora del día (0-23); opcional un día concreto.",
     "input_schema": {"type": "object", "properties": {"dia": {"type": "string"}}}},
    {"name": "caidas_bruscas", "description": "Caídas bruscas de disponibilidad (porcentaje respecto a la ventana anterior).",
     "input_schema": {"type": "object", "properties": {"min_pct": {"type": "number"}, "limite": {"type": "integer"}}}},
]


def ejecutar(nombre, a):
    if nombre == "resumen_general": return data.resumen()
    if nombre == "estadisticas_dia": return data.dia_detalle(a["dia"])
    if nombre == "ranking_dias": return data.ranking_dias(a["por"], a.get("limite", 3), a.get("mayor", True))
    if nombre == "comparar_dias": return data.comparar_dias(a["a"], a["b"])
    if nombre == "valor_en_momento": return data.valor_en(a["momento"])
    if nombre == "perfil_por_hora": return data.perfil_horario(a.get("dia"))
    if nombre == "caidas_bruscas": return data.caidas(a.get("min_pct", 30), a.get("limite", 5))
    return {"error": "herramienta desconocida"}


def _respaldo(pregunta):
    """Sin IA: reglas simples por palabras clave (modo degradado)."""
    p = pregunta.lower()
    fecha = re.search(r"2026-\d\d-\d\d", p)
    if fecha: return "[respaldo] " + json.dumps(data.dia_detalle(fecha.group()), ensure_ascii=False), []
    if "caída" in p or "caida" in p: return "[respaldo] " + json.dumps(data.caidas(30, 5), ensure_ascii=False), []
    if "hora" in p: return "[respaldo] " + json.dumps(data.perfil_horario(), ensure_ascii=False), []
    return "[respaldo] " + json.dumps(data.resumen(), ensure_ascii=False), []


def responder(historial):
    """historial: lista de {role, content}. Devuelve (texto, herramientas_usadas)."""
    clave = os.getenv("ANTHROPIC_API_KEY")
    ultima = historial[-1]["content"]
    if not clave:
        return _respaldo(ultima)
    try:
        import anthropic
        cli = anthropic.Anthropic(api_key=clave)
        msgs = [{"role": m["role"], "content": m["content"]} for m in historial[-10:]]
        usadas = []
        for _ in range(5):                       # máximo 5 rondas de herramientas
            r = cli.messages.create(model=MODELO, max_tokens=700, system=SISTEMA,
                                    tools=HERRAMIENTAS, messages=msgs)
            if r.stop_reason != "tool_use":
                return "".join(b.text for b in r.content if b.type == "text"), usadas
            msgs.append({"role": "assistant", "content": r.content})
            resultados = []
            for b in r.content:
                if b.type == "tool_use":
                    usadas.append({"herramienta": b.name, "args": b.input})
                    resultados.append({"type": "tool_result", "tool_use_id": b.id,
                                       "content": json.dumps(ejecutar(b.name, b.input), ensure_ascii=False)})
            msgs.append({"role": "user", "content": resultados})
        return "No pude completar la consulta, intenta reformular.", usadas
    except Exception as e:
        print("Error IA:", e)
        t, u = _respaldo(ultima)
        return t, u
