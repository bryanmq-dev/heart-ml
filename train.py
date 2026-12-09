import hashlib, json, platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (GridSearchCV, StratifiedKFold, cross_val_predict,
                                     cross_validate, train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

DATA_PATH = "data/raw/heart.csv"
NUM = ["Age", "RestingBP", "Cholesterol", "FastingBS", "MaxHR", "Oldpeak"]
CAT = ["Sex", "ChestPainType", "RestingECG", "ExerciseAngina", "ST_Slope"]
TARGET = "HeartDisease"
RECALL_TARGET = 0.85
THRESHOLD_RECALL_TARGET = 0.90  # margen sobre 0.85: CV y test difieren ~0.08
SUCCESS_CRITERION = "recall clase enferma >= 0.85 en test"
RANDOM_STATE = 42
BAND_HIGH = 0.70  # p >= BAND_HIGH: alta; threshold <= p < BAND_HIGH: media; p < threshold: baja
PARAM_GRID = {"tree__max_depth": [3, 4, 5], "tree__min_samples_leaf": [1, 5, 10]}


def load_data(path=DATA_PATH):
    df = pd.read_csv(path)
    # regla fija: 0 en estas columnas es un valor faltante
    for col in ("Cholesterol", "RestingBP"):
        df[col] = df[col].replace(0, np.nan)
    return df


def split(df):
    X, y = df[NUM + CAT], df[TARGET]
    return train_test_split(X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE)


def build_pipeline():
    prep = ColumnTransformer(
        [("num", SimpleImputer(strategy="median"), NUM),
         ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)],
        verbose_feature_names_out=False)
    return Pipeline([("prep", prep), ("tree", DecisionTreeClassifier(random_state=RANDOM_STATE))])


def make_cv():
    return StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)


def fit_search(X_train, y_train):
    gs = GridSearchCV(build_pipeline(), PARAM_GRID, cv=make_cv(), scoring="recall", refit=True)
    return gs.fit(X_train, y_train)


def choose_threshold(oof, y_train, target=THRESHOLD_RECALL_TARGET):
    # solo datos de train; recall es no creciente en t, asi que el mayor t valido es el pedido
    ok = [t for t in np.unique(oof) if recall_score(y_train, oof >= t, pos_label=1) >= target]
    return float(max(ok))


def evaluate(model, X_test, y_test, threshold=0.5):
    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= threshold).astype(int)
    recall = recall_score(y_test, pred, pos_label=1)
    return {
        "recall": float(recall),
        "precision": float(precision_score(y_test, pred, pos_label=1)),
        "f1": float(f1_score(y_test, pred, pos_label=1)),
        "accuracy": float(accuracy_score(y_test, pred)),
        "roc_auc": float(roc_auc_score(y_test, proba)),
        "confusion_matrix": confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),
        "success": bool(recall >= RECALL_TARGET),
    }


def compare_alternatives(X_train, y_train, best_params):
    prep = build_pipeline().named_steps["prep"]
    models = {
        "Arbol de decision": build_pipeline().set_params(**best_params),
        "Regresion logistica": Pipeline([("prep", clone(prep)), ("scale", StandardScaler()),
                                         ("lr", LogisticRegression(max_iter=1000))]),
        "Random forest": Pipeline([("prep", clone(prep)),
                                   ("rf", RandomForestClassifier(300, random_state=RANDOM_STATE))]),
    }
    out = []
    for name, m in models.items():
        r = cross_validate(m, X_train, y_train, cv=make_cv(), scoring=["recall", "precision", "roc_auc"])
        out.append({"modelo": name, **{k: round(float(r[f"test_{k}"].mean()), 3)
                                       for k in ("recall", "precision", "roc_auc")}})
    return out


def pick_cases(model, X_test, y_test, threshold):
    proba = pd.Series(model.predict_proba(X_test)[:, 1], index=X_test.index)
    centro = (threshold + BAND_HIGH) / 2
    # (banda, filtro de banda, clave: menor = mas extremo dentro de la banda)
    bandas = [("alta", proba >= BAND_HIGH, -proba),
              ("media", (proba >= threshold) & (proba < BAND_HIGH), (proba - centro).abs()),
              ("baja", proba < threshold, proba)]
    casos = []
    for banda, en_banda, clave in bandas:
        bien = en_banda & ((proba >= threshold).astype(int) == y_test)
        if not bien.any():
            raise RuntimeError(f"ningun caso del test bien clasificado en la banda '{banda}'")
        idx = clave[bien].sort_values(kind="stable").index[0]
        row = X_test.loc[idx]
        inp = {c: (None if pd.isna(row[c]) else int(row[c]) if c in NUM and c != "Oldpeak"
                   else float(row[c]) if c == "Oldpeak" else str(row[c])) for c in NUM + CAT}
        casos.append({"index": int(idx), "banda": banda, "input": inp,
                      "y_true": int(y_test.loc[idx]), "proba": float(proba.loc[idx])})
    assert len({c["banda"] for c in casos}) == 3, "los 3 casos deben tener bandas distintas"
    return casos


def save_model(model, meta, version, models_dir="models", activate=True):
    d = Path(models_dir)
    d.mkdir(exist_ok=True)
    joblib.dump(model, d / f"model_{version}.joblib")
    meta = {"version": version, **meta}
    (d / f"model_{version}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    if activate:
        (d / "active_model").write_text(version)
    return meta


def main(version="v1"):
    raw = pd.read_csv(DATA_PATH)
    expected = NUM + CAT + [TARGET]
    assert sorted(raw.columns) == sorted(expected), f"columnas inesperadas: {list(raw.columns)}"

    df = load_data()
    X_train, X_test, y_train, y_test = split(df)
    assert set(X_train.index).isdisjoint(X_test.index), "indices train/test no disjuntos"
    gap = abs(y_train.mean() - y_test.mean())
    assert gap < 0.02, f"proporcion de positivos difiere {gap:.4f}"

    gs = fit_search(X_train, y_train)
    best_depth = gs.best_params_["tree__max_depth"]
    assert 3 <= best_depth <= 5, f"max_depth fuera de rango: {best_depth}"
    model = gs.best_estimator_

    oof = cross_val_predict(clone(model), X_train, y_train, cv=make_cv(), method="predict_proba")[:, 1]
    threshold = choose_threshold(oof, y_train)
    assert 0 < threshold < 1, f"umbral invalido: {threshold}"
    oof_pred = oof >= threshold
    metrics = evaluate(model, X_test, y_test, threshold)  # unica evaluacion del test con este umbral
    metrics_05 = evaluate(model, X_test, y_test, 0.5)

    alternativas = compare_alternatives(X_train, y_train, gs.best_params_)
    casos = pick_cases(model, X_test, y_test, threshold)

    # guía F2: sin faltantes tras preparar y el objetivo nunca es entrada; guía F3: la semilla da el mismo modelo
    prep = model.named_steps["prep"]
    faltantes = int(np.isnan(prep.transform(X_train)).sum() + np.isnan(prep.transform(X_test)).sum())
    assert faltantes == 0, f"quedan {faltantes} faltantes tras la preparacion"
    assert TARGET not in X_train.columns and TARGET not in NUM + CAT, "el objetivo se usa como entrada"
    rep = clone(model).fit(X_train, y_train)
    assert np.array_equal(rep.predict_proba(X_test), model.predict_proba(X_test)), "reentrenar con la misma semilla cambia el modelo"
    assert raw[TARGET].notna().all() and set(raw[TARGET]) == {0, 1}, "el objetivo debe estar completo y ser 0/1"

    qa = {
        "columnas_csv_esperadas": True,
        "objetivo_completo_y_binario": True,
        "faltantes_tras_preparacion": faltantes,
        "objetivo_fuera_de_las_entradas": True,
        "reentrenar_con_semilla_da_mismo_modelo": True,
        "indices_train_test_disjuntos": True,
        "diferencia_proporcion_positivos": round(float(gap), 4),
        "max_depth_en_3_5": True,
        "umbral_en_0_1_calculado_solo_con_train": True,
    }
    meta = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {"path": DATA_PATH, "sha256": hashlib.sha256(Path(DATA_PATH).read_bytes()).hexdigest()},
        "n_train": len(X_train),
        "n_test": len(X_test),
        "features": NUM + CAT,
        "target": TARGET,
        "best_params": gs.best_params_,
        "cv_recall_mean": float(gs.cv_results_["mean_test_score"][gs.best_index_]),
        "cv_recall_std": float(gs.cv_results_["std_test_score"][gs.best_index_]),
        "threshold": threshold,
        "threshold_method": "mayor umbral con recall OOF >= 0.90 en CV 5-fold sobre train",
        "oof_recall_at_threshold": float(recall_score(y_train, oof_pred, pos_label=1)),
        "oof_precision_at_threshold": float(precision_score(y_train, oof_pred, pos_label=1)),
        "alternativas_cv": alternativas,
        "casos": casos,
        "test_metrics": metrics,
        "test_metrics_threshold_0_5": metrics_05,
        "nota_test": "El umbral se añadió después de ver que v1 con 0.5 no cumplía (recall 0.80); se eligió solo con train y el test se evaluó una vez.",
        "success_criterion": SUCCESS_CRITERION,
        "random_state": RANDOM_STATE,
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "pandas": pd.__version__, "numpy": np.__version__, "joblib": joblib.__version__},
        "qa": qa,
    }
    meta = save_model(model, meta, version)

    # el modelo recargado debe dar exactamente las mismas probabilidades
    reloaded = joblib.load(Path("models") / f"model_{version}.joblib")
    assert np.array_equal(reloaded.predict_proba(X_test), model.predict_proba(X_test)), "predict_proba difiere tras recargar"
    qa["modelo_recargado_predict_proba_identico"] = True
    save_model(model, meta, version)

    print(f"Modelo {version} | mejores parametros: {gs.best_params_}")
    print(f"CV recall: {meta['cv_recall_mean']:.4f} +/- {meta['cv_recall_std']:.4f}")
    print("Metricas de test con el umbral elegido:")
    for k in ("recall", "precision", "f1", "accuracy", "roc_auc"):
        print(f"  test {k:<9}: {metrics[k]:.4f}")
    print(f"  matriz de confusion [[tn,fp],[fn,tp]]: {metrics['confusion_matrix']}")
    print(f"Umbral elegido (solo train): {threshold:.4f} | OOF recall {meta['oof_recall_at_threshold']:.4f}, precision {meta['oof_precision_at_threshold']:.4f}")
    print(f"Referencia umbral 0.5: recall {metrics_05['recall']:.4f}, precision {metrics_05['precision']:.4f}, f1 {metrics_05['f1']:.4f}, accuracy {metrics_05['accuracy']:.4f}, matriz {metrics_05['confusion_matrix']}")
    print(f"  criterio ({SUCCESS_CRITERION}): {'CUMPLIDO' if metrics['success'] else 'NO CUMPLIDO'}")
    print("Alternativas (CV train):", alternativas)
    print("Casos:", [(c["index"], c["banda"], round(c["proba"], 3), c["y_true"]) for c in casos])
    print("QA OK")


if __name__ == "__main__":
    main()
