# A revisar — Fase 6 (etapa): Docker y despliegue

> Soporte de la fase 5 de CRISP-ML(Q) «Despliegue»: el sitio publicado es el entregable.

## Qué se hizo
- `Dockerfile` (python:3.14-slim, usuario uid 1000, healthcheck a /api/model, 1 worker, `--proxy-headers`).
- `docker-compose.yml`: puerto solo en `127.0.0.1:8000` (únicamente el reverse proxy llega → la IP de X-Forwarded-For es fiable para el rate limit); volúmenes `./models` y `./data`.
- `README.md`: reproducción local, endpoints, flujo feedback → export → retrain → reiniciar, despliegue en VPS con Caddy (HTTPS automático) y nota de nginx (`proxy_buffering off` para el SSE).
- Verificado con Docker real: build, healthy en ~6 s, uid 1000, /, /api/model, /api/qa/cases (3 ok), predict, stream nodo a nodo (~0,35 s), feedback → `data/feedback.db` en el host, export dentro del contenedor. Imagen 712 MB.

## Checklist (en el VPS)
- [ ] `data/raw/heart.csv` y `models/` deben estar en el repo clonado: el volumen `./data` tapa lo que trae la imagen.
- [ ] `sudo chown -R 1000:1000 data models` si el usuario del VPS no es uid 1000.
- [ ] DNS del dominio → IP del VPS antes de arrancar Caddy (si no, no obtiene el certificado).
- [x] Stream detrás de Caddy y nginx reales: verificado (ver abajo).
- [x] Integrantes completados. [ ] Publicar el enlace.

## Active recall
1. ¿Por qué el puerto se publica en 127.0.0.1 y no en 0.0.0.0?
2. ¿Por qué un solo worker?
3. ¿Qué pasa con el modelo nuevo tras `retrain.py` si no reinicias el contenedor?
4. ¿Por qué el contenedor no corre como root?

## Cambios posteriores que afectan a esta fase
- Verificación final: SSE probado detrás de Caddy y de nginx reales (eventos cada ~0,35 s, sin buffering). Rate limit: con Caddy, 30 pasan y la 31 recibe 429 aunque el cliente falsee X-Forwarded-For; con nginx y `$proxy_add_x_forwarded_for` se podía saltar (32 × 200) → README corregido a `proxy_set_header X-Forwarded-For $remote_addr;` y re-verificado (30 × 200 + 429).
