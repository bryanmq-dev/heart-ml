import json
import shutil
import sqlite3

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app as app_module
import export_feedback
import retrain
import train as T

COLS = list(pd.read_csv("data/raw/heart.csv", nrows=0).columns)


def test_retrain_flujo(tmp_path):
    shutil.copytree("models", tmp_path / "models")
    X_train, X_test, y_train, _ = T.split(T.load_data())
    fb = X_train.head(20).assign(HeartDisease=y_train.head(20))
    fb.loc[fb.index[:5], "HeartDisease"] = 1 - fb["HeartDisease"][:5]  # etiquetas invertidas
    en_test = X_test.head(2).assign(HeartDisease=1)
    csv = tmp_path / "fb.csv"
    pd.concat([fb, en_test]).fillna({"Cholesterol": 0, "RestingBP": 0})[COLS].to_csv(csv, index=False)

    meta = retrain.retrain(str(csv), str(tmp_path / "models"))
    assert meta["version"] == "v2" and (tmp_path / "models" / "model_v2.joblib").exists()
    assert meta["entrenado_con"] == {"n_original_train": len(X_train), "n_feedback_usado": 20,
                                     "n_feedback_excluido_por_test": 2}
    assert meta["n_test"] == 184
    activo = (tmp_path / "models" / "active_model").read_text()
    assert activo == ("v2" if meta["comparacion"]["promovido"] else "v1")
    assert json.loads((tmp_path / "models" / "model_v2.json").read_text())["comparacion"]["version_activa"] == "v1"


def test_retrain_sin_feedback_utilizable(tmp_path):
    shutil.copytree("models", tmp_path / "models")
    csv = tmp_path / "fb.csv"
    pd.DataFrame(columns=COLS).to_csv(csv, index=False)
    with pytest.raises(SystemExit) as e:
        retrain.retrain(str(csv), str(tmp_path / "models"))
    assert e.value.code and not (tmp_path / "models" / "model_v2.json").exists()


def test_export_feedback(tmp_path):
    db = tmp_path / "f.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE feedback (prediction_id TEXT, input_json TEXT, prediction INTEGER, probability REAL, "
                "model_version TEXT, correct INTEGER, etiqueta_corregida INTEGER, created_at TEXT)")
    base = {"Age": 54, "Sex": "M", "ChestPainType": "ASY", "RestingBP": 140, "Cholesterol": 239, "FastingBS": 0,
            "RestingECG": "Normal", "MaxHR": 150, "ExerciseAngina": "N", "Oldpeak": 1.0, "ST_Slope": "Flat"}
    con.execute("INSERT INTO feedback VALUES ('a',?,1,0.9,'v1',1,NULL,'t')", (json.dumps(base),))
    con.execute("INSERT INTO feedback VALUES ('b',?,1,0.9,'v1',0,0,'t')", (json.dumps({**base, "Cholesterol": None}),))
    con.commit()
    con.close()
    out = tmp_path / "o.csv"
    assert export_feedback.export(str(db), str(out)) == 2
    df = pd.read_csv(out)
    assert list(df.columns) == COLS
    assert df["HeartDisease"].tolist() == [1, 0] and df["Cholesterol"].tolist() == [239, 0]


def test_export_sin_feedback(tmp_path):
    out = tmp_path / "o.csv"
    assert export_feedback.export(str(tmp_path / "no_existe.db"), str(out)) == 0
    assert list(pd.read_csv(out).columns) == COLS


def test_stats_senal(tmp_path, monkeypatch):
    monkeypatch.setenv("FEEDBACK_DB", str(tmp_path / "f.db"))
    with TestClient(app_module.app) as c:
        s = c.get("/api/stats").json()["senal_reentrenamiento"]
    assert s["min_feedback"] == 30 and s["recall_minimo"] == 0.80 and s["activa"] is False and s["motivo"]
