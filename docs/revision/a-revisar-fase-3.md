# A revisar — Fase 3 (etapa): API y tests

> Corresponde a CRISP-ML(Q) fase 5 «Despliegue» (y su QA).

## Qué se hizo
- `app.py` (FastAPI): carga el modelo activo UNA vez (lifespan), solo `predict_proba`.
- Endpoints: GET /api/model, GET /api/tree, POST /api/predict, POST /api/predict/stream (SSE), POST /api/feedback, GET /api/stats.
- Bandas: p ≥ 0,70 «Derivar con prioridad a cardiología»; 0,44 ≤ p < 0,70 «Evaluación cardiológica programada; control en 3 meses»; p < 0,44 «Chequeo rutinario; repetir si aparecen síntomas».
- SQLite `data/feedback.db`: tablas `predictions` y `feedback` separadas del CSV original; PK impide doble feedback (409).
- Rate limit en memoria: 30/min predict, 20/min feedback. Sin IPs en DB.
- Casos precargados (reales del test, bien clasificados):
  - 305 alta (p=1,0): ST ascendente, dolor asintomático, Oldpeak 1,5 > 0,45, FC máx 127 ≤ 132,5 → hoja de 13 pacientes, todos enfermos.
  - 308 media (p=0,6): misma ruta pero Oldpeak 0,5 y FC máx 138 > 132,5 → hoja de 20 pacientes, 60 % enfermos. Muestra lo cerca que está de los cortes.
  - 234 baja (p=0,0): ST ascendente, dolor atípico, 54 años ≤ 56,5, FC máx 140 → hoja de 141 pacientes, ninguno enfermo en train.
- 11 tests pytest en verde.

## Checklist
- [ ] `.venv/bin/python -m pytest -q` → 11 passed.
- [ ] Probar a mano una entrada inválida (edad 5) → 422.
- [ ] Recordar: arrancar desde la raíz del proyecto (rutas relativas).

## Active recall
1. ¿Por qué la API nunca reentrena?
2. ¿Por qué el feedback va en tabla separada y no al CSV?
3. ¿Qué garantiza que un prediction_id tenga un solo feedback?
4. ¿Por qué hay pocas probabilidades distintas (1,0 / 0,6 / 0,0…)?

## Cambios posteriores que afectan a esta fase
- (pendiente) Etapa 6: uvicorn con `--proxy-headers` para que el rate limit vea la IP real detrás del reverse proxy.
- Etapa 4: `app.py` cambió: `/api/model` ahora expone `n_train`, `n_test`, `qa`, `oof_recall_at_threshold` y `band_high`; nueva función compartida `score(p)` y endpoint `GET /api/qa/cases` (verifica los casos sin guardar en SQLite ni gastar rate limit). Tests: 12.
- Etapa 6: resuelto el pendiente: uvicorn corre con `--proxy-headers` y el puerto solo escucha en 127.0.0.1, así el rate limit ve la IP real del visitante.
- Etapa 6: `requirements.txt` mete pytest y httpx en la imagen de producción (no molesta, ~pocos MB; se podría separar en requirements-dev.txt).
