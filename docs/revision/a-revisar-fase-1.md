# A revisar — Fase 1 (etapa): inspección del dataset

> Corresponde a CRISP-ML(Q) fase 1 «Entendimiento del problema y de los datos».

## Qué se hizo
- Descarga del CSV «Heart Failure Prediction» (fedesoriano, Kaggle 2021) a `data/raw/heart.csv` sin modificar (sha256 `948420b0…a49b`).
- Perfilado: 918 filas × 12 columnas, 0 NaN, 0 duplicados. Target `HeartDisease`: 508 enfermos (55,3 %) / 410 sanos.
- Hallazgos: Cholesterol = 0 en 172 filas (faltante disfrazado), RestingBP = 0 en 1, Oldpeak < 0 en 13 (válido), 79 % hombres.
- Target = presencia ACTUAL de enfermedad coronaria (angiografía > 50 % de estrechamiento), no evento futuro. Fuente: UCI (docs/fuentes.md).
- Criterio de éxito fijado ANTES de entrenar: recall de la clase enferma ≥ 0,85 en test.

## Checklist
- [ ] ¿Las columnas documentadas en el sitio son exactamente las 12 del CSV? (QA automático: `qa.columnas_csv_esperadas`)
- [ ] ¿La fase 1 del sitio dice «presencia actual», no «riesgo futuro»?
- [ ] ¿La tabla de variables explica los códigos TA/ATA/NAP/ASY, Normal/ST/LVH, Up/Flat/Down?
- [x] Licencia de Kaggle confirmada después (etapa de verificación) vía API pública: ODbL (base de datos), contenidos © autores originales.

## Active recall
1. ¿Por qué un colesterol de 0 no es un dato real y qué riesgo trae dejarlo así?
2. ¿Qué diferencia práctica hay entre predecir «presencia actual» y «evento a 10 años»?
3. ¿Por qué el criterio de éxito se fija antes de ver resultados?

## Cambios posteriores que afectan a esta fase
- Etapa 2: el criterio NO se cumplió (recall test 0,824). El criterio NO se cambió a posteriori: se mantiene y se declara el incumplimiento.
- Etapa 3: 2 de los 3 casos precargados (305, 308) tienen colesterol faltante → la decisión de tratar 0 como faltante se ve en el sitio.
- Guía para no médicos (F1, #guia): cada variable en lenguaje llano + % con enfermedad por grupo calculado del CSV (tests/test_guia.py recalcula cada cifra). Advierte el sesgo de selección (pacientes ya derivados a estudio) y que asociación ≠ causa. El 88 % de enfermos entre «colesterol no medido» respalda no usar el indicador de faltante (fase 2).
