import asyncio, json, os, sqlite3, time, uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from train import BAND_HIGH, CAT, NUM

BANDS = {
    "alta": "Derivar con prioridad a cardiología",
    "media": "Evaluación cardiológica programada; control en 3 meses",
    "baja": "Chequeo rutinario; repetir la evaluación si aparecen síntomas",
}
RATE_WINDOW = 60  # segundos
RATE_LIMITS = {"predict": 30, "feedback": 20}
MIN_FEEDBACK = 30  # señal de reentrenamiento: respuestas mínimas y recall mínimo del feedback
RECALL_MINIMO = 0.80
_c = lambda x: f"{x:.2f}".replace(".", ",")  # coma decimal, como el resto del sitio

# shortcut: limitador en memoria por proceso, vale con 1 worker; con varios workers usar Redis o similar.
_hits = defaultdict(deque)


def rate_limit(bucket):
    def dep(request: Request):
        q, now = _hits[(bucket, request.client.host)], time.monotonic()
        while q and now - q[0] > RATE_WINDOW:
            q.popleft()
        if len(q) >= RATE_LIMITS[bucket]:
            raise HTTPException(429, "Demasiadas solicitudes; espera un minuto.")
        q.append(now)
    return Depends(dep)


class PatientIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    Age: int = Field(ge=18, le=100)
    Sex: Literal["M", "F"]
    ChestPainType: Literal["TA", "ATA", "NAP", "ASY"]
    RestingBP: int = Field(ge=70, le=250)
    Cholesterol: Optional[int] = Field(None, ge=85, le=650)  # None = faltante
    FastingBS: Literal[0, 1]
    RestingECG: Literal["Normal", "ST", "LVH"]
    MaxHR: int = Field(ge=60, le=220)
    ExerciseAngina: Literal["Y", "N"]
    Oldpeak: float = Field(ge=-3.0, le=7.0)
    ST_Slope: Literal["Up", "Flat", "Down"]


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prediction_id: str
    correct: bool


@contextmanager
def db():
    con = sqlite3.connect(app.state.db_path)
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:  # commit / rollback
            yield con
    finally:
        con.close()


def band_of(p, threshold):
    return "alta" if p >= BAND_HIGH else "media" if p >= threshold else "baja"


def fmt(x):
    return f"{round(float(x), 2):g}"


def build_nodes(pipe, threshold):
    names = list(pipe["prep"].get_feature_names_out())
    t = pipe["tree"].tree_
    counts = np.rint(t.value[:, 0, :] * t.n_node_samples[:, None]).astype(int)
    assert (counts.sum(axis=1) == t.n_node_samples).all(), "los conteos por clase no suman samples"
    nodes = []
    for i in range(t.node_count):
        n = int(t.n_node_samples[i])
        proba = counts[i, 1] / n
        node = {"id": i, "depth": 0, "is_leaf": bool(t.children_left[i] == -1), "samples": n,
                "value": counts[i].tolist(), "proba": float(proba), "class": int(proba >= threshold)}
        if not node["is_leaf"]:
            feat = names[t.feature[i]]
            node.update(feature=feat, threshold=float(t.threshold[i]),
                        left=int(t.children_left[i]), right=int(t.children_right[i]))
            base = next((c for c in CAT if feat.startswith(c + "_")), None)
            if base:
                node.update(base_feature=base, label=f"{base} = {feat[len(base) + 1:]}",
                            left_label="no", right_label="sí")
            else:
                node.update(base_feature=feat, label=f"{feat} ≤ {fmt(t.threshold[i])}",
                            left_label="sí", right_label="no")
        nodes.append(node)
    for n in nodes:  # profundidad: los hijos tienen id mayor que el padre
        if not n["is_leaf"]:
            nodes[n["left"]]["depth"] = nodes[n["right"]]["depth"] = n["depth"] + 1
    return nodes


@asynccontextmanager
async def lifespan(app):
    models_dir = Path(os.environ.get("MODELS_DIR", "models"))
    version = (models_dir / "active_model").read_text().strip()
    app.state.model = joblib.load(models_dir / f"model_{version}.joblib")
    app.state.meta = json.loads((models_dir / f"model_{version}.json").read_text())
    app.state.nodes = build_nodes(app.state.model, app.state.meta["threshold"])
    app.state.medians = dict(zip(NUM, app.state.model["prep"].named_transformers_["num"].statistics_))
    app.state.db_path = os.environ.get("FEEDBACK_DB", "data/feedback.db")
    Path(app.state.db_path).parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS predictions (
                prediction_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, input_json TEXT NOT NULL,
                prediction INTEGER NOT NULL, probability REAL NOT NULL, model_version TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS feedback (
                prediction_id TEXT PRIMARY KEY REFERENCES predictions(prediction_id),
                input_json TEXT NOT NULL, prediction INTEGER NOT NULL, probability REAL NOT NULL,
                model_version TEXT NOT NULL, correct INTEGER NOT NULL, etiqueta_corregida INTEGER,
                created_at TEXT NOT NULL);""")
    yield


app = FastAPI(lifespan=lifespan)


def score(p: PatientIn):
    """Calculo puro (sin SQLite): lo comparten /api/predict y /api/qa/cases."""
    s, meta, nodes = app.state, app.state.meta, app.state.nodes
    data = p.model_dump()
    df = pd.DataFrame([{k: (np.nan if v is None else v) for k, v in data.items()}], columns=NUM + CAT)
    proba = float(s.model.predict_proba(df)[0, 1])
    ind = s.model["tree"].decision_path(s.model["prep"].transform(df))
    ids = ind.indices[ind.indptr[0]:ind.indptr[1]].tolist()  # ids crecientes = orden raiz -> hoja
    path = []
    for cur, nxt in zip(ids, ids[1:]):
        n = nodes[cur]
        v = data[n["base_feature"]]
        if v is None:
            v = f"faltante (imputado: {fmt(s.medians[n['base_feature']])})"
        path.append({"node": cur, "label": n["label"], "feature": n["base_feature"], "case_value": v,
                     "result": n["left_label"] if nxt == n["left"] else n["right_label"], "next": nxt})
    leaf = nodes[ids[-1]]
    path.append({"node": leaf["id"], "is_leaf": True, "proba": leaf["proba"], "class": leaf["class"],
                 "samples": leaf["samples"]})
    band = band_of(proba, meta["threshold"])
    return {"probability": proba, "class": int(proba >= meta["threshold"]),
            "threshold": meta["threshold"], "band": band, "recommendation": BANDS[band],
            "model_version": meta["version"], "path": path}


def run_prediction(p: PatientIn):
    out = {"prediction_id": str(uuid.uuid4()), **score(p)}
    with db() as con:
        con.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?)",
                    (out["prediction_id"], datetime.now(timezone.utc).isoformat(), json.dumps(p.model_dump()),
                     out["class"], out["probability"], out["model_version"]))
    return out


@app.get("/api/model")
def get_model():
    m = app.state.meta
    keys = ("version", "created_at", "threshold", "best_params", "alternativas_cv", "casos", "features", "nota_test",
            "n_train", "n_test", "qa", "oof_recall_at_threshold", "target", "random_state")
    return {**{k: m[k] for k in keys}, "band_high": BAND_HIGH, "test_metrics": m["test_metrics"],
            "test_metrics_threshold_0_5": m["test_metrics_threshold_0_5"],
            "cv_recall": {"mean": m["cv_recall_mean"], "std": m["cv_recall_std"]}}


@app.get("/api/qa/cases")
def qa_cases():
    """Control de calidad de F5: misma funcion que /api/predict, sin escribir en SQLite ni rate limit."""
    out = []
    for c in app.state.meta["casos"]:
        r = score(PatientIn(**c["input"]))
        out.append({"index": c["index"], "banda_esperada": c["banda"], "proba_guardada": c["proba"],
                    "proba_api": r["probability"], "banda_api": r["band"],
                    "ok": abs(r["probability"] - c["proba"]) < 1e-9 and r["band"] == c["banda"]})
    return out


@app.get("/api/tree")
def get_tree():
    return {"nodes": app.state.nodes}


@app.post("/api/predict", dependencies=[rate_limit("predict")])
def predict(p: PatientIn):
    return run_prediction(p)


@app.post("/api/predict/stream", dependencies=[rate_limit("predict")])
async def predict_stream(p: PatientIn):
    out = await asyncio.to_thread(run_prediction, p)
    delay = float(os.environ.get("STREAM_DELAY", "0.35"))

    async def events():
        for step in out["path"]:
            yield f"event: node\ndata: {json.dumps(step, ensure_ascii=False)}\n\n"
            await asyncio.sleep(delay)
        yield f"event: result\ndata: {json.dumps(out, ensure_ascii=False)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/feedback", dependencies=[rate_limit("feedback")])
def feedback(f: FeedbackIn):
    with db() as con:
        row = con.execute("SELECT input_json, prediction, probability, model_version FROM predictions "
                          "WHERE prediction_id=?", (f.prediction_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "prediction_id desconocido")
        try:
            con.execute("INSERT INTO feedback VALUES (?,?,?,?,?,?,?,?)",
                        (f.prediction_id, *row, int(f.correct), None if f.correct else 1 - row[1],
                         datetime.now(timezone.utc).isoformat()))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "ya existe feedback para esta predicción")
    return {"ok": True}


@app.get("/api/stats")
def stats():
    with db() as con:
        rows = con.execute("SELECT prediction, correct FROM feedback").fetchall()
    tn = fp = fn = tp = 0
    for pred, ok in rows:
        real = pred if ok else 1 - pred
        tn, fp, fn, tp = tn + (real == 0 and pred == 0), fp + (real == 0 and pred == 1), \
            fn + (real == 1 and pred == 0), tp + (real == 1 and pred == 1)
    total, correctas = len(rows), sum(ok for _, ok in rows)
    recall = tp / (tp + fn) if tp + fn else None
    if total < MIN_FEEDBACK:
        motivo = f"Sin evaluar: hay {total} de {MIN_FEEDBACK} respuestas necesarias."
    elif recall is None:
        motivo = "No calculable: ninguna respuesta corresponde a un paciente realmente enfermo."
    elif recall < RECALL_MINIMO:
        motivo = f"Recall del feedback {_c(recall)} < {_c(RECALL_MINIMO)}; correspondería reentrenar."
    else:
        motivo = f"Recall del feedback {_c(recall)} ≥ {_c(RECALL_MINIMO)}; no hace falta reentrenar."
    return {"total": total, "correctas": correctas,
            "pct_correctas": correctas / total if total else None,
            "matriz": [[tn, fp], [fn, tp]], "recall_feedback": recall,
            "senal_reentrenamiento": {"min_feedback": MIN_FEEDBACK, "recall_minimo": RECALL_MINIMO,
                                      "activa": total >= MIN_FEEDBACK and recall is not None and recall < RECALL_MINIMO,
                                      "motivo": motivo}}


# al final: el montaje en "/" taparia las rutas /api declaradas despues
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
