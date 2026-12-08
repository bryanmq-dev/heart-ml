# Decisiones para el texto del sitio (aprobadas por el usuario)

## Fase 1
- Target = presencia actual de enfermedad coronaria (angiografía > 50 %), no evento futuro.
- Criterio de éxito: recall clase enferma >= 0.85 en test.

## Fase 2
- Cholesterol == 0 (172 filas, 19 %) y RestingBP == 0 (1) son faltantes → NaN → mediana dentro del Pipeline (ajustada solo con train). Sin indicador de faltante: los ceros se concentran en una fuente (Suiza) con mucha enfermedad; el indicador enseñaría un artefacto de recolección.
- Oldpeak negativo (13 filas) se conserva: depresión negativa = elevación del ST, posible.
- Sin escalado: los árboles cortan por umbral, son invariantes a transformaciones monótonas.
- 79 % hombres → sesgo poblacional (fase 6).

## Fase 3
- Árbol elegido por legibilidad (ruta nodo a nodo para el médico), no por rendimiento.
- Alternativas consideradas (CV 5-fold solo train): árbol d=4 recall 0.882 / AUC 0.905; regresión logística 0.867 / 0.922; random forest 0.894 / 0.928. El árbol cede ~0.02 de AUC a cambio de ser explicable. 11 variables no son "muchas" para la logística: no es ese el argumento.
- Umbral 0.44 elegido con predicciones OOF de train (recall OOF 0.90). Declarar: se añadió tras ver que 0.5 no cumplía; test evaluado una sola vez.

## Fase 4
- CRITERIO NO CUMPLIDO: recall test 0.824 (< 0.85). Matriz [[62,20],[18,84]].
- Consideración: 18 de 102 enfermos (≈18 %) quedan como falsos negativos. Con estos datos el modelo NO sirve para descartar a nadie; un "chequeo rutinario" no excluye enfermedad. En un problema clínico el falso negativo es el error caro. Brecha CV (0.88–0.90) vs test (0.82): test pequeño (102 positivos, ±~0.04).

## Fase 6
- Señal de reentrenamiento ya justificada por el incumplimiento.
- Riesgo de falsos negativos + sesgo poblacional (Europa/EE. UU., 79 % hombres, nivel del mar) + altura de La Paz (ver fuentes.md).
