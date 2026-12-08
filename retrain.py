import argparse, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.base import clone
from sklearn.metrics import precision_score, recall_score
from sklearn.model_selection import cross_val_predict

import train as T

METRICS = ("recall", "precision", "f1", "accuracy", "roc_auc")


def next_version(models_dir):
    nums = [int(m.group(1)) for p in Path(models_dir).glob("model_v*.json") if (m := re.fullmatch(r"model_v(\d+)\.json", p.name))]
    return f"v{max(nums) + 1}"


def decide(new, act):
    if not new["recall"] > act["recall"]:
        return False, f"recall no mejora ({new['recall']:.4f} <= {act['recall']:.4f})"
    peores = [k for k in METRICS[1:] if new[k] < act[k]]
    if peores:
        return False, "recall mejora pero empeoran: " + ", ".join(peores)
    return True, "recall mejora y precision, f1, accuracy y roc_auc no empeoran"


def retrain(feedback_csv="data/feedback_dataset.csv", models_dir="models"):
    X_train, X_test, y_train, y_test = T.split(T.load_data())
    assert len(X_test) == 184, f"n_test inesperado: {len(X_test)}"

    fb = T.load_data(feedback_csv)
    fb_antes = len(fb)
    # filas del feedback identicas a alguna del test (NaN == NaN en el merge): contaminarian la evaluacion
    en_test = fb.merge(X_test.drop_duplicates(), on=T.NUM + T.CAT, how="left", indicator=True)["_merge"].eq("both").to_numpy()
    fb = fb[~en_test]
    excluidas = fb_antes - len(fb)
    if fb.empty:
        raise SystemExit(f"Sin feedback utilizable ({fb_antes} filas, {excluidas} excluidas por coincidir con el test). No se crea version.")
    Xf = fb[T.NUM + T.CAT].set_axis(range(10**6, 10**6 + len(fb)))  # indices que no chocan con los originales
    X_tr = pd.concat([X_train, Xf])
    y_tr = pd.concat([y_train, fb[T.TARGET].set_axis(Xf.index)])
    assert set(X_tr.index).isdisjoint(X_test.index), "el test aparece en el entrenamiento"

    gs = T.fit_search(X_tr, y_tr)
    model = gs.best_estimator_
    oof = cross_val_predict(clone(model), X_tr, y_tr, cv=T.make_cv(), method="predict_proba")[:, 1]
    threshold = T.choose_threshold(oof, y_tr)
    oof_pred = oof >= threshold
    metrics = T.evaluate(model, X_test, y_test, threshold)  # siempre sobre el test original
    activa_v = (Path(models_dir) / "active_model").read_text().strip()
    activa = json.loads((Path(models_dir) / f"model_{activa_v}.json").read_text())["test_metrics"]
    promovido, motivo = decide(metrics, activa)

    version = next_version(models_dir)
    meta = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {"path": T.DATA_PATH, "sha256": hashlib.sha256(Path(T.DATA_PATH).read_bytes()).hexdigest()},
        "n_train": len(X_tr), "n_test": len(X_test),
        "entrenado_con": {"n_original_train": len(X_train), "n_feedback_usado": len(fb),
                          "n_feedback_excluido_por_test": excluidas},
        "features": T.NUM + T.CAT, "target": T.TARGET,
        "best_params": gs.best_params_,
        "cv_recall_mean": float(gs.cv_results_["mean_test_score"][gs.best_index_]),
        "cv_recall_std": float(gs.cv_results_["std_test_score"][gs.best_index_]),
        "threshold": threshold,
        "threshold_method": "mayor umbral con recall OOF >= 0.90 en CV 5-fold sobre el entrenamiento (original + feedback)",
        "oof_recall_at_threshold": float(recall_score(y_tr, oof_pred, pos_label=1)),
        "oof_precision_at_threshold": float(precision_score(y_tr, oof_pred, pos_label=1)),
        "alternativas_cv": T.compare_alternatives(X_tr, y_tr, gs.best_params_),
        "casos": T.pick_cases(model, X_test, y_test, threshold),
        "test_metrics": metrics,
        "test_metrics_threshold_0_5": T.evaluate(model, X_test, y_test, 0.5),
        "nota_test": "Evaluado sobre el test original (no usado en el entrenamiento); el feedback es juicio de usuarios, no verdad clinica.",
        "comparacion": {"version_activa": activa_v, "metricas_activa": activa, "metricas_nueva": metrics,
                        "promovido": promovido, "motivo": motivo},
        "success_criterion": T.SUCCESS_CRITERION, "random_state": T.RANDOM_STATE,
        "qa": {"n_test_184": True, "test_fuera_del_entrenamiento": True},
    }
    meta = T.save_model(model, meta, version, models_dir, activate=promovido)

    print(f"{'metrica':<10}{'activa ' + activa_v:>14}{'nueva ' + version:>14}")
    for k in METRICS:
        print(f"{k:<10}{activa[k]:>14.4f}{metrics[k]:>14.4f}")
    print(f"Entrenado con {len(X_train)} originales + {len(fb)} de feedback ({excluidas} excluidas por coincidir con el test).")
    print(f"Veredicto: {'PROMOVIDO ' + version if promovido else 'NO promovido (sigue ' + activa_v + ')'} - {motivo}")
    print("Recordatorio: la API carga el modelo al arrancar; reinicia el servicio para usar la nueva version.")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--feedback-csv", default="data/feedback_dataset.csv")
    ap.add_argument("--models-dir", default="models")
    a = ap.parse_args()
    retrain(a.feedback_csv, a.models_dir)
