"""La guía de la fase 1 no puede mentir: sus cifras se recalculan desde data/raw/heart.csv."""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
GUIA = json.loads(re.search(r'<script type="application/json" id="guia-datos">(.*?)</script>', HTML, re.S).group(1))
df = pd.read_csv(ROOT / "data" / "raw" / "heart.csv")
# 0 = faltante en estas dos columnas (misma regla que train.py)
chol, bp = df.Cholesterol.where(df.Cholesterol != 0), df.RestingBP.where(df.RestingBP != 0)

REGLAS = {  # extremos inclusivos donde se indica; las comparaciones con NaN dan False
    "Age": {"<45": df.Age < 45, "45–54": df.Age.between(45, 54), "55–64": df.Age.between(55, 64), "65+": df.Age >= 65},
    "Sex": {"Hombres": df.Sex == "M", "Mujeres": df.Sex == "F"},
    "ChestPainType": {"Asintomático": df.ChestPainType == "ASY", "Típica": df.ChestPainType == "TA",
                      "No anginoso": df.ChestPainType == "NAP", "Atípica": df.ChestPainType == "ATA"},
    "RestingBP": {"<120": bp < 120, "120–139": bp.between(120, 139), "140+": bp >= 140},
    "Cholesterol": {"<200": chol < 200, "200–239": chol.between(200, 239), "240+": chol >= 240, "No medido": df.Cholesterol == 0},
    "FastingBS": {">120": df.FastingBS == 1, "≤120": df.FastingBS == 0},
    "RestingECG": {"ST": df.RestingECG == "ST", "LVH": df.RestingECG == "LVH", "Normal": df.RestingECG == "Normal"},
    "MaxHR": {"<120": df.MaxHR < 120, "120–149": df.MaxHR.between(120, 149), "150+": df.MaxHR >= 150},
    "ExerciseAngina": {"Sí": df.ExerciseAngina == "Y", "No": df.ExerciseAngina == "N"},
    "Oldpeak": {"≤0": df.Oldpeak <= 0, "0–1,5": (df.Oldpeak > 0) & (df.Oldpeak <= 1.5), ">1,5": df.Oldpeak > 1.5},
    "ST_Slope": {"Plana": df.ST_Slope == "Flat", "Descendente": df.ST_Slope == "Down", "Ascendente": df.ST_Slope == "Up"},
}


def test_media_global():
    assert round(df.HeartDisease.mean() * 100) == GUIA["media"] == 55


def test_mismas_variables_y_grupos():
    assert set(GUIA["variables"]) == set(REGLAS)
    for var, reglas in REGLAS.items():
        assert [g["etiqueta"] for g in GUIA["variables"][var]["grupos"]] == list(reglas), var


def test_cifras_de_cada_grupo():
    for var, reglas in REGLAS.items():
        for g in GUIA["variables"][var]["grupos"]:
            sel = df[reglas[g["etiqueta"]]]
            assert (g["n"], g["pct"]) == (len(sel), round(sel.HeartDisease.mean() * 100)), (var, g["etiqueta"])


def test_cada_variable_tiene_su_barra_en_el_html():
    assert set(re.findall(r'<ul class="g-bars[^"]*" data-var="(\w+)"', HTML)) == set(REGLAS)
