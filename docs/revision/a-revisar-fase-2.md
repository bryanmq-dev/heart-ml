# A revisar — Fase 2 (etapa): train.py y métricas

> Corresponde a CRISP-ML(Q) fases 2 «Preparación», 3 «Modelado» y 4 «Evaluación».

## Qué se hizo
- `train.py`: ceros → NaN; split estratificado 80/20 (734/184) ANTES de ajustar; Pipeline (mediana + OneHot + árbol), sin escalado.
- GridSearchCV solo en train (max_depth 3–5, min_samples_leaf 1/5/10, scoring recall) → max_depth 4, min_samples_leaf 10. CV recall 0,882 ± 0,060.
- Umbral 0,44 elegido con predicciones OOF de train (recall OOF 0,90). DECLARADO: se añadió tras ver que con 0,5 no se cumplía (recall 0,804).
- Test (umbral 0,44): recall 0,824, precisión 0,808, F1 0,816, AUC 0,848, matriz [[62,20],[18,84]] → **criterio NO cumplido**.
- Decisión: no seguir ajustando contra el test (lo invalidaría). 18 de 102 enfermos = falsos negativos → el modelo no sirve para descartar.
- Comparación (CV en train): árbol 0,882/0,905 (recall/AUC), logística 0,867/0,922, random forest 0,894/0,928. Se elige el árbol por legibilidad.
- Artefactos: `models/model_v1.joblib`, `model_v1.json` (métricas, QA, versiones), `models/active_model`.

## Checklist
- [ ] Re-ejecutar `python3 train.py` → mismas métricas y «QA OK».
- [ ] ¿El sitio declara que el umbral vino después de ver el test?
- [ ] ¿La fase 3 usa la legibilidad, no «hay muchas variables», como argumento?
- [ ] ¿La fase 4 dice claramente «no se cumple» y advierte de falsos negativos?

## Active recall
1. ¿Por qué el split va antes de la imputación por mediana?
2. ¿Por qué un árbol no necesita escalado?
3. ¿Por qué bajar el umbral sube el recall y baja la precisión?
4. ¿Por qué no se siguió probando cosas hasta pasar 0,85?

## Cambios posteriores que afectan a esta fase
- Etapa 3: `train.py` ganó `compare_alternatives`, `pick_cases` y `BAND_HIGH = 0.70`; `app.py` importa `NUM`, `CAT`, `BAND_HIGH` desde `train.py` → cambiar esas constantes cambia la API.
- Etapa 3: el json ahora guarda `alternativas_cv` y `casos`; las métricas de v1 se re-verificaron idénticas.
- Etapa 5: `save_model(..., activate=True)` ganó el parámetro `activate`; `retrain.py` lo usa para no tocar `active_model` si la nueva versión no se promueve. v1 no cambia.
