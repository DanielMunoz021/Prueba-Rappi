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
ESTILO: conversa en español, tuteando, como un colega analista que explica con calma. Primero la respuesta
directa en una frase; luego, si aporta, 1 o 2 datos de apoyo. Máximo 4 o 5 líneas, sin títulos ni tablas.
Escribe los números con punto de miles (3.208.767), las horas en formato 12 h (4:01 p. m.) y las fechas como
"6 de febrero". Usa **negrita** solo para la cifra o la fecha clave. Si hay una caída o un hallazgo raro,
explica qué significa en términos simples (tiendas que dejaron de estar visibles para los clientes).
Termina, solo cuando sea útil, con una pregunta corta que invite a seguir (por ejemplo, comparar con otro día).
FOCO: responde SOLO a la última pregunta del usuario. El historial sirve únicamente para entender referencias
como "ese día" o "y el otro". No retomes comparaciones o temas anteriores si no los pidió ahora, y no cuentes
tu proceso interno (nada de "ya reconfirmé", "como te di antes" ni "voy a consultar"). Si "el incidente" no se
aclara, es la caída del 10 de febrero hacia las 3:30 p. m.
DASHBOARD: llama a mostrar_en_dashboard SOLO cuando el usuario pida explícitamente ver, mostrar o comparar días
("muéstrame", "ver", "compara"); nunca para explicaciones o preguntas de cifras. Si la llamas, di brevemente
que ya lo ve en la gráfica. Usa la sección VISTA ACTUAL (si existe) para resolver "este día", "ese día" o "aquí".
REGLAS: usa siempre las herramientas para obtener cifras; nunca inventes números. Si piden algo que los datos
no tienen (por ejemplo, por ciudad o por tienda), dilo con naturalidad y ofrece lo que sí puedes responder.
Si el mensaje es un saludo o charla, responde breve y amable."""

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
    {"name": "mostrar_en_dashboard", "description": "Cambia la gráfica principal del dashboard del usuario. Úsala cuando pida ver, mostrar o comparar días. 'dia' en formato YYYY-MM-DD (entre 2026-02-01 y 2026-02-11); 'comparar_con' es un segundo día opcional para superponer ambas curvas.",
     "input_schema": {"type": "object", "properties": {"dia": {"type": "string"}, "comparar_con": {"type": "string"}}, "required": ["dia"]}},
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
    if nombre == "mostrar_en_dashboard":
        validos = {d["dia"] for d in data.diario()}
        pedidos = [x for x in (a.get("dia"), a.get("comparar_con")) if x]
        if any(x not in validos for x in pedidos):
            return {"ok": False, "error": "fecha fuera del rango 2026-02-01 a 2026-02-11"}
        return {"ok": True, "mensaje": "La gráfica del dashboard ya muestra: " + " vs ".join(pedidos)}
    return {"error": "herramienta desconocida"}


def _n(x): return f"{int(x):,}".replace(",", ".")


def _respaldo(pregunta):
    """Sin IA: reglas simples por palabras clave (modo degradado), en lenguaje natural."""
    p = pregunta.lower()
    nota = "\n\n(Modo básico: el asistente de IA no está disponible ahora mismo.)"
    fecha = re.search(r"2026-\d\d-\d\d", p)
    if fecha:
        d = data.dia_detalle(fecha.group())
        if isinstance(d, dict) and "promedio" in d:
            return (f"El {d.get('dia', fecha.group())} hubo en promedio **{_n(d['promedio'])}** tiendas visibles, "
                    f"con un pico de **{_n(d['maximo'])}** a las {d.get('hora_pico', '')}." + nota), []
    if "caída" in p or "caida" in p or "cayó" in p or "incidente" in p:
        c = data.caidas(30, 3)
        if c:
            lin = "\n".join(f"- {x['momento'][:16]}: bajó {abs(x['caida_pct'])} % ({_n(x['antes'])} → {_n(x['despues'])})" for x in c)
            return "Estas fueron las caídas más fuertes:\n" + lin + nota, []
    if "hora" in p or "pico" in p:
        h = max(data.perfil_horario(), key=lambda x: x["promedio"])
        return f"En promedio, la hora con más tiendas visibles es las **{h['hora']}:00**, con unas {_n(h['promedio'])} tiendas." + nota, []
    r = data.resumen()
    return ("Del 1 al 11 de febrero hubo en promedio **%s** tiendas visibles; el máximo fue **%s** (%s)."
            % (_n(r["promedio"]), _n(r["maximo"]), str(r["momento_maximo"])[:16]) + nota), []


def responder(historial, vista=None):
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
        sistema = SISTEMA + (f"\n\nVISTA ACTUAL del dashboard del usuario: {vista}" if vista else "")

        def _texto(r):
            return "".join(b.text for b in r.content if b.type == "text").strip()

        for _ in range(5):                       # máximo 5 rondas de herramientas
            r = cli.messages.create(model=MODELO, max_tokens=1500, system=sistema,
                                    tools=HERRAMIENTAS, messages=msgs)
            if r.stop_reason != "tool_use":
                t = _texto(r)
                if not t and usadas:             # la IA no redactó nada: la obligamos a responder en texto
                    msgs.append({"role": "assistant", "content": r.content or [{"type": "text", "text": "."}]})
                    msgs.append({"role": "user", "content": "Responde ahora en texto, en lenguaje natural, con lo que obtuviste."})
                    r2 = cli.messages.create(model=MODELO, max_tokens=1500, system=sistema, tools=HERRAMIENTAS,
                                             tool_choice={"type": "none"}, messages=msgs)
                    t = _texto(r2)
                if not t:                        # último recurso: respuesta por reglas, nunca vacía
                    t = _respaldo(ultima)[0].replace("\n\n(Modo básico: el asistente de IA no está disponible ahora mismo.)", "")
                return t, usadas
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
