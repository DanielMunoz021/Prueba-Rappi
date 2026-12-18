# Dashboard de disponibilidad de tiendas + Chatbot (Rappi Makers · Interns Tech/AI)

Aplicación web con (1) un **dashboard** de la serie histórica `synthetic_monitoring_visible_stores`
(tiendas visibles/online, cada 10 s, 1–11 feb 2026, hora de Colombia) y (2) un **chatbot** que responde
preguntas sobre esos mismos datos.

## Decisiones técnicas (y por qué)
- **FastAPI + pandas**: los ~200 CSV originales se unieron en un solo archivo limpio (`scripts/prepare_data.py`);
  pandas lo carga una vez y calcula todo (resúmenes, por día, por hora, caídas).
- **Una sola capa de análisis (`app/data.py`)** compartida por los gráficos y el chatbot: lo que dice el chat
  coincide siempre con lo que se ve en el dashboard.
- **Chatbot con tool use (function calling)** en `app/ai.py`: el modelo (Claude) no recibe los 67.000 datos;
  recibe una descripción y 7 herramientas, decide cuál llamar, nosotros calculamos con pandas y él redacta.
  Ventajas: cifras exactas (no inventa), barato, rápido y auditable (la UI muestra qué herramienta consultó).
- **Modo respaldo** sin API key o si la API falla: respuestas por reglas, la demo no se cae.
- **Frontend sin build** (HTML + Chart.js): despliegue simple, nada que compilar.
- **Caídas bruscas**: se ignoran los huecos de madrugada y los bordes de la captura para no reportar falsos positivos.

## Hallazgos
- Ciclo diario: arranca ~6:00, pico entre 15:00 y 17:00, baja por la noche; fines de semana (7–8 feb) con menos tiendas.
- El **10 feb ~15:25–15:30** las tiendas visibles cayeron de ~5,7 M a ~1,8 M (−68 %) y solo se recuperaron parcialmente.

## Ejecutar local
```
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
copy .env.example .env     # poner ANTHROPIC_API_KEY (opcional)
uvicorn app.main:app --reload
```
Pruebas: `pytest -q`

## Despliegue (Railway)
Repo en GitHub → Railway → *New Project → Deploy from GitHub*. Variables: `ANTHROPIC_API_KEY`.
Comando de inicio (ya en `Procfile`): `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

## Límites y siguientes pasos
- Una sola métrica agregada: sin tienda/ciudad no se puede hacer análisis por tienda.
- Con más tiempo: detección de anomalías estadística, alertas, caché y pruebas del chatbot con un LLM simulado.

## Uso de IA en el desarrollo
Claude Code para estructurar y escribir el código por pasos pequeños (revisado y probado por mí) y la API de Claude para el chatbot.
