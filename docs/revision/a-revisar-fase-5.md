# A revisar — Fase 5 (etapa): feedback y reentrenamiento

> Corresponde a CRISP-ML(Q) fase 6 «Monitoreo y mantenimiento».

## Qué se hizo
- `export_feedback.py`: tabla `feedback` → `data/feedback_dataset.csv` con el MISMO esquema que `heart.csv` (orden de columnas del original, colesterol faltante → 0). Etiqueta = predicción si «correcta», la opuesta si «errada».
- `retrain.py`: nueva versión vN+1 = train original + feedback. Excluye del feedback las filas idénticas a filas del test (los casos precargados vienen del test). Evalúa SIEMPRE en el test original (184). Promueve solo si sube el recall y no baja precisión, F1, accuracy ni AUC; si no, deja la versión guardada pero `active_model` intacto.
- `/api/stats` → `senal_reentrenamiento` (≥ 30 feedbacks y recall del feedback < 0,80).
- 17 tests en verde.
- Ensayo real en carpeta temporal: 40 feedbacks sobre filas de train → v2 recall 0,843 (v1 0,824), todo lo demás igual o mejor → PROMOVIDO. Sigue < 0,85.

## Checklist
- [ ] Tras promover, REINICIAR el servicio (la API carga el modelo solo al arrancar).
- [ ] Ejecutar export/retrain desde la raíz del proyecto.
- [ ] No sobreinterpretar el ensayo: el feedback salió de las propias predicciones de v1 sobre filas de train.

## Active recall
1. ¿Por qué se excluyen del feedback las filas que coinciden con el test?
2. ¿Por qué se evalúa en el test original y nunca en el feedback?
3. ¿Por qué la regla de promoción exige no empeorar nada además de subir el recall?
4. ¿Qué pasa si el feedback es malintencionado?

## Limitaciones a declarar
- Cada reentrenamiento compara contra el MISMO test: tras muchas versiones, elegir «la que mejor da en test» acaba sobreajustándose al test. Con el tiempo hace falta un test nuevo (idealmente datos locales de Bolivia).
- Añadir filas casi duplicadas de train ya cambió el árbol (v2 con 40 filas): el modelo es sensible a pocos datos; el feedback puede mover el umbral y las hojas.

## Cambios posteriores que afectan a esta fase
- Etapa 6: en Docker, export y retrain se ejecutan con `docker compose run --rm web python …` y luego `docker compose restart web`.
- Estilos migrados de CSS puro a Tailwind CSS v4 (CLI con build real; `static/app.css` se genera y no se versiona). Mismo diseño: el F5 sigue sin scroll en ≥ 1280×700 y el árbol no cambia de geometría. Cambios menores: los campos numéricos inválidos ahora también se marcan en rojo, y las marcas ✓/✗ de los controles de calidad quedan alineadas con la primera línea de texto.
