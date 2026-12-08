import json
import sqlite3

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app as app_module

CASE = {"Age": 54, "Sex": "M", "ChestPainType": "ASY", "RestingBP": 140, "Cholesterol": 239,
        "FastingBS": 0, "RestingECG": "Normal", "MaxHR": 150, "ExerciseAngina": "N",
        "Oldpeak": 1.0, "ST_Slope": "Flat"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FEEDBACK_DB", str(tmp_path / "feedback.db"))
    monkeypatch.setenv("STREAM_DELAY", "0")
    app_module._hits.clear()
    with TestClient(app_module.app) as c:
        yield c


def test_casos_coinciden_con_modelo(client):
    casos = client.get("/api/model").json()["casos"]
    recs = set()
    for c in casos:
        df = pd.DataFrame([{k: (np.nan if v is None else v) for k, v in c["input"].items()}])
        esperado = app_module.app.state.model.predict_proba(df)[0, 1]
        r = client.post("/api/predict", json=c["input"]).json()
        assert r["probability"] == esperado
        recs.add(r["recommendation"])
    assert len(casos) == 3 and len(recs) == 3


@pytest.mark.parametrize("cambio", [{"Age": 5}, {"RestingBP": 400}, {"ChestPainType": "XX"}, {"extra": 1}, {"Age": None}])
def test_entradas_invalidas(client, cambio):
    body = {**CASE, **cambio}
    if cambio == {"Age": None}:
        del body["Age"]
    assert client.post("/api/predict", json=body).status_code == 422


def test_cholesterol_faltante(client):
    # Age > 56.5, ST_Slope Up y dolor no ASY llevan al nodo "Cholesterol <= 231" del arbol v1
    r = client.post("/api/predict", json={**CASE, "Age": 60, "ST_Slope": "Up", "ChestPainType": "NAP", "Cholesterol": None})
    assert r.status_code == 200
    chol = [s for s in r.json()["path"] if s.get("feature") == "Cholesterol"]
    assert chol and chol[0]["case_value"].startswith("faltante (imputado:")


def test_feedback_y_stats(client, tmp_path):
    ids = [client.post("/api/predict", json=CASE).json() for _ in range(3)]
    ok, mal, otro = ids
    assert client.post("/api/feedback", json={"prediction_id": ok["prediction_id"], "correct": True}).status_code == 200
    assert client.post("/api/feedback", json={"prediction_id": ok["prediction_id"], "correct": True}).status_code == 409
    assert client.post("/api/feedback", json={"prediction_id": "no-existe", "correct": True}).status_code == 404
    assert client.post("/api/feedback", json={"prediction_id": mal["prediction_id"], "correct": False}).status_code == 200
    s = client.get("/api/stats").json()
    assert s["total"] == 2 and s["correctas"] == 1 and s["pct_correctas"] == 0.5
    p = ok["class"]  # misma entrada: misma prediccion; la correcta fija la etiqueta real = p, la incorrecta 1-p
    m = [[0, 0], [0, 0]]
    m[p][p] += 1
    m[1 - p][p] += 1
    assert s["matriz"] == m
    con = sqlite3.connect(tmp_path / "feedback.db")
    rows = dict(con.execute("SELECT prediction_id, etiqueta_corregida FROM feedback"))
    assert rows[ok["prediction_id"]] is None and rows[mal["prediction_id"]] == 1 - mal["class"]


def test_tree_y_hoja(client):
    nodes = client.get("/api/tree").json()["nodes"]
    assert len(nodes) == app_module.app.state.model["tree"].tree_.node_count
    r = client.post("/api/predict", json=CASE).json()
    hoja = r["path"][-1]
    n = nodes[hoja["node"]]
    assert n["is_leaf"] and n["proba"] == pytest.approx(hoja["proba"]) == pytest.approx(r["probability"])


def test_stream_coincide_con_predict(client):
    pred = client.post("/api/predict", json=CASE).json()
    text = client.post("/api/predict/stream", json=CASE).text
    evs = [(e.split("\n")[0][7:], json.loads(e.split("\n")[1][6:])) for e in text.strip().split("\n\n")]
    assert [n for t, n in evs if t == "node"] == pred["path"]
    assert evs[-1][0] == "result" and evs[-1][1]["probability"] == pred["probability"]


def test_rate_limit(client):
    codes = [client.post("/api/predict", json=CASE).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429


def test_qa_cases_sin_efectos_secundarios(client, tmp_path):
    r = client.get("/api/qa/cases").json()
    assert len(r) == 3 and all(c["ok"] for c in r)
    assert {c["banda_api"] for c in r} == {"alta", "media", "baja"}
    assert client.get("/api/model").json()["band_high"] == 0.70
    con = sqlite3.connect(tmp_path / "feedback.db")
    assert con.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0
    con.close()
    for _ in range(40):  # sin rate limit
        assert client.get("/api/qa/cases").status_code == 200
