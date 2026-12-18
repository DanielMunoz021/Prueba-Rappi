from fastapi.testclient import TestClient
from app.main import app
from app import data

c = TestClient(app)


def test_salud(): assert c.get("/salud").json() == {"ok": True}
def test_resumen(): assert c.get("/api/resumen").json()["maximo"] > 1_000_000
def test_serie():
    j = c.get("/api/serie?resolucion=1h").json(); assert len(j["ts"]) == len(j["v"]) > 100
def test_resolucion_invalida(): assert c.get("/api/serie?resolucion=xx").status_code == 400
def test_diario(): assert len(c.get("/api/diario").json()) == 11
def test_chat_respaldo(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = c.post("/api/chat", json={"mensajes": [{"role": "user", "content": "resumen"}]}); assert r.status_code == 200
def test_chat_vacio(): assert c.post("/api/chat", json={"mensajes": [{"role": "user", "content": " "}]}).status_code == 400
def test_valor_en(): assert data.valor_en("2026-02-05 15:00")["tiendas_visibles"] > 0
