# A revisar — Fase 4 (etapa): frontend

> Es el sitio que documenta las 6 fases de CRISP-ML(Q); la fase 5 es el playground.

## Qué se hizo
- `static/index.html`, `app.js` y estilos en Tailwind CSS v4 compilados a `static/app.css` (build local, sin CDNs), servidos por la misma app.
- SPA con una vista por fase (Inicio + F1–F6), stepper clicable con ✓/✗ por QA, botones Anterior/Siguiente, `#fase-N` en la URL, flechas ← →.
- Aviso «Apoyo a la decisión» fijo en todas las vistas.
- Fase 5 (playground): casos precargados + formulario a la izquierda; árbol SVG horizontal a la derecha con la ruta iluminada nodo a nodo desde el stream SSE; lista de pasos en texto; resultado con banda/recomendación; Correcta/Errada y contador.
- Números leídos de `/api/model` (no escritos a mano).
- Controles de calidad ejecutados al cargar: F1 columnas, F2 split disjunto/estratificado, F3 profundidad y umbral solo con train, F4 matriz suma n_test y recall recalculado, F5 `/api/qa/cases`, F6 matriz de feedback suma el total.

## Checklist
- [ ] Recorrer las 7 vistas con Anterior/Siguiente y con el stepper.
- [ ] Ver la animación real del caso 2 (la captura solo mostró el estado final).
- [ ] Probar en móvil (el árbol hace scroll horizontal < 640 px).
- [ ] Revisar textos de fase 1, 2 e Inicio (no se vieron renderizados tras el cambio a vistas).
- [x] Integrantes completados.

## Active recall
1. ¿Por qué se usa fetch + ReadableStream y no EventSource para el stream?
2. ¿Qué comprueba el QA de la fase 5 y por qué no guarda predicciones?
3. ¿Por qué el árbol se dibujó horizontal?
4. ¿Qué significa el color de una hoja y por qué nunca es la única señal?

## Cambios posteriores que afectan a esta fase
- Etapa 5: la fase 6 lee la señal de reentrenamiento de `/api/stats` (`senal_reentrenamiento`: ≥ 30 feedbacks y recall < 0,80) en vez de constantes en JS; el texto de F6 ya describe `retrain.py`. Detalle pendiente: el `motivo` de la API usa punto decimal y el resto del sitio coma.
- Verificación final: vistas Inicio, F1–F4 revisadas renderizadas (✓ en todos los controles); móvil 390 px: el stepper se salía de pantalla → en < 640 px se ocultan la marca y los nombres de fases no activas. Licencia ODbL añadida en F1 y pie. Pendiente menor: la «Nota de transparencia» (texto del json) usa punto decimal («0.5», «0.80»).
- Rediseño (dark mode): Geist/Geist Mono autoalojadas (static/fonts, OFL, 84 KB); tokens de color con contraste ≥ 6,6:1; sin kickers ni barras laterales; ✓/✗ como SVG. Transiciones entre fases con View Transitions direccionales (sale 140 ms, entra 260 ms, curvas ease-out fuertes); teclado y atrás/adelante sin animación. Árbol: atenuado al predecir, cada arista se dibuja con un punto que viaja por ella, la ruta vira al color de su banda al llegar a la hoja, la probabilidad cuenta hasta su valor; reduced-motion = solo fundidos. Verificado en Chrome real (tiempos medidos, data-rb=alta, hoja teñida). Favicon SVG inline (antes 404).
- Layout a pantalla completa: grid de 12 columnas a ancho completo; cada vista cabe sin scroll en escritorio (verificado 1280×720, 1440×800, 1920×1000 con Playwright y en Chrome real a 1869×954 y 1239×741); por debajo de 1024 px de ancho o 640 de alto vuelve el scroll. F5 en tres columnas (formulario · árbol escalado al panel · resultado/ruta/feedback); explicaciones secundarias en <details>. Árbol: hojas a DY 32 / alto 28 para que no queden pegadas (letra efectiva 11 px a 1239×741). Límite conocido: 1024×640 aún hace scroll en F1, F4, F5 y F6.
- Rediseño por heurísticas de Nielsen (ver heuristicas-nielsen.md): fases de texto en flujo regular (contenedor 1440 px, lectura ≤ 70ch); F5 sigue como app sin scroll desde 1280×700 (antes 1024×640). F2 con el código real de train.py por punto (tests/test_snippets.py verifica que cada línea existe en train.py y que las verificaciones de pandas dan lo que dicen). Árbol con etiquetas en español, texto 9 unidades, ampliación máxima 1,3× (≈ 11,7 px en pantallas grandes); verificado en Chrome real: 0 textos fuera de su caja, 0 solapes. Aviso en franja propia bajo la navegación.
- Árbol: hojas en una línea («92 % · alta»; n en el title) con separación de 9 unidades entre hojas; letra mínima 9,7 px a 1280×720, 10,9 a 1440×800, 11,7 a 1869×954; 0 solapes (tree_check). Enlace «¿Qué significa cada dato?» en F5 → guía de F1.
