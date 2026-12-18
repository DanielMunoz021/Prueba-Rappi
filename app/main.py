from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app import ai, data

app = FastAPI(title="Rappi · Dashboard de disponibilidad + Chatbot")


class Mensaje(BaseModel):
    role: str
    content: str


class Chat(BaseModel):
    mensajes: List[Mensaje]
    vista: Optional[str] = None


@app.get("/salud")
def salud(): return {"ok": True}


@app.get("/api/resumen")
def resumen(): return data.resumen()


@app.get("/api/serie")
def serie(inicio: str = None, fin: str = None, resolucion: str = "1h"):
    if resolucion not in {"1min", "5min", "10min", "30min", "1h", "1D"}:
        raise HTTPException(400, "resolución no válida")
    return data.serie(inicio, fin, resolucion)


@app.get("/api/diario")
def diario(): return data.diario()


@app.get("/api/horario")
def horario(dia: str = None): return data.perfil_horario(dia)


@app.get("/api/caidas")
def caidas(min_pct: float = 30, limite: int = 10): return data.caidas(min_pct, limite)


@app.post("/api/chat")
def chat(c: Chat):
    if not c.mensajes or not c.mensajes[-1].content.strip():
        raise HTTPException(400, "Mensaje vacío")
    texto, usadas = ai.responder([m.model_dump() for m in c.mensajes], c.vista)
    return {"respuesta": texto, "herramientas": usadas}


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="front")
