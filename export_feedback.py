"""El feedback es juicio del usuario, no verdad clinica: no es etiqueta confiable por si sola.
Se exporta aparte (data/feedback_dataset.csv) y nunca se mezcla con data/raw."""
import json, os, sqlite3
from pathlib import Path

import pandas as pd

from train import DATA_PATH


def export(db_path, out_path):
    cols = list(pd.read_csv(DATA_PATH, nrows=0).columns)  # mismo orden que el original
    rows = []
    if Path(db_path).exists():
        con = sqlite3.connect(db_path)
        data = con.execute("SELECT input_json, prediction, correct, etiqueta_corregida FROM feedback").fetchall()
        con.close()
        for inp, pred, ok, corr in data:
            r = json.loads(inp)
            if r.get("Cholesterol") is None:
                r["Cholesterol"] = 0  # el original codifica faltantes como 0
            rows.append({**r, "HeartDisease": pred if ok else corr})
    df = pd.DataFrame(rows, columns=cols)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    return len(df)


if __name__ == "__main__":
    out = "data/feedback_dataset.csv"
    n = export(os.environ.get("FEEDBACK_DB", "data/feedback.db"), out)
    print(f"{n} filas exportadas a {out}" + ("" if n else " (no hay feedback: solo cabecera)"))
