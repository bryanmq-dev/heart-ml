# heart-ml

Clasificador de presencia de enfermedad cardíaca (dataset Heart Failure Prediction, 918 registros, 11 variables) con un árbol de decisión de profundidad 4 elegido para ser explicable. La web muestra el recorrido del árbol nodo a nodo para cada caso, permite dar feedback sobre la predicción y el feedback sirve para reentrenar una nueva versión del modelo.

> **Aviso:** proyecto educativo. No es un dispositivo médico ni un diagnóstico; no sustituye la valoración de un profesional sanitario.

## Estructura

| Ruta | Contenido |
|---|---|
| `app.py` | API FastAPI + sitio estático; carga el modelo una vez y solo hace `predict_proba` |
| `train.py` | Entrenamiento y evaluación (genera `models/model_v1.*`) |
| `retrain.py` | Reentrenamiento con el dataset original + feedback exportado |
| `export_feedback.py` | Exporta el feedback de SQLite a `data/feedback_dataset.csv` |
| `static/` | Interfaz web: `index.html`, `app.js` y los estilos en Tailwind (`src/app.css` → `app.css`, generado) |
| `package.json` | Solo compila el CSS (Tailwind v4); la app corre en Python |
| `models/` | Modelos versionados (`model_vN.joblib/json`) y `active_model` |
| `data/raw/heart.csv` | Dataset original (nunca se mezcla con el feedback) |
| `tests/` | pytest |
| `docs/` | Decisiones, fuentes y revisiones por fase |

## Reproducir en local

```bash
python -m venv .venv && source .venv/bin/activate   # en fish: source .venv/bin/activate.fish
pip install -r requirements.txt
python train.py        # esperado: recall test 0,824 -> criterio (recall >= 0,85) NO CUMPLIDO
pytest
uvicorn app:app --port 8000
```

Abrir http://127.0.0.1:8000. El CSS se compila aparte (ver «Desarrollo del frontend»): sin `static/app.css` la página sale sin estilos.

## Desarrollo del frontend

Los estilos son clases de Tailwind CSS v4 en `static/index.html` y `static/app.js`; `static/src/app.css` define los tokens (colores, tipografías, easings) y los pocos estilos que no caben en utilidades (árbol SVG, transiciones entre vistas, bloque de código). `static/app.css` se genera y no se versiona.

```bash
npm install            # una vez (Node 22+)
npm run dev:css        # terminal 1: recompila al guardar
uvicorn app:app --reload --port 8000   # terminal 2
```

`npm run build:css` compila una vez, minificado. No hace falta hacerlo para Docker: el `Dockerfile` compila el CSS en una etapa con Node y la imagen final solo lleva Python.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/model` | Metadatos y métricas del modelo activo |
| GET | `/api/qa/cases` | Control de calidad: casos guardados vs. predicción actual |
| GET | `/api/tree` | Nodos del árbol |
| POST | `/api/predict` | Predicción y camino por el árbol (con rate limit) |
| POST | `/api/predict/stream` | Igual, como SSE nodo a nodo (con rate limit) |
| POST | `/api/feedback` | Registra si la predicción fue correcta (con rate limit) |
| GET | `/api/stats` | Resumen del feedback y señal de reentrenamiento |

## Flujo de feedback y reentrenamiento

1. Los usuarios envían feedback desde la web (`data/feedback.db`).
2. `python export_feedback.py` genera `data/feedback_dataset.csv`.
3. `python retrain.py` entrena una nueva versión en `models/`.
4. Reiniciar la API para que cargue el modelo nuevo (la API nunca reentrena).

El feedback es juicio del usuario, no verdad clínica.

## Levantarlo con Docker (local o VPS)

Requisito: Docker con Compose v2. Un solo contenedor sirve la API y el frontend.

```bash
git clone https://github.com/bryanmq-dev/heart-ml.git
cd heart-ml
docker compose up -d --build
```

Abrir http://localhost:8000. Si el puerto 8000 está ocupado: `PORT=8080 docker compose up -d --build`.

- El feedback (SQLite) y los modelos viven en volúmenes de Docker (`heart-ml_data`, `heart-ml_models`): sobreviven a reinicios y a `docker compose down`. Para empezar de cero: `docker compose down -v`.
- El volumen de modelos se llena con el modelo de la imagen solo la primera vez. Si el repo trae un modelo nuevo, hay que recrearlo: `docker compose down && docker volume rm heart-ml_models && docker compose up -d --build`.
- Actualizar tras un `git pull`: `docker compose up -d --build`.
- Ver logs: `docker compose logs -f web`. Detener: `docker compose down`.

## Producción (sin puertos expuestos)

`docker-compose.prod.yml` no publica ningún puerto: el contenedor solo es alcanzable por la red de Docker `proxy`, donde debe estar tu reverse proxy con HTTPS. No requiere variables de entorno.

```bash
docker network create proxy        # una vez, si tu proxy no la creó ya
docker compose -f docker-compose.prod.yml up -d --build
```

En el proxy, el destino es `http://heart-ml:8000`. Ejemplo con Caddy en la misma red:

```
dominio.example {
    reverse_proxy heart-ml:8000
}
```

Si tu proxy usa otra red (por ejemplo Coolify usa `coolify`): `PROXY_NETWORK=coolify docker compose -f docker-compose.prod.yml up -d --build`. Para reentrenar o ver logs, agrega `-f docker-compose.prod.yml` a los comandos de abajo.

Reentrenar dentro del contenedor:

```bash
docker compose run --rm web python export_feedback.py && docker compose run --rm web python retrain.py && docker compose restart web
```

La API usa 1 worker porque el rate limit está en memoria. El puerto solo se publica en `127.0.0.1:8000`; para exponerlo hace falta un reverse proxy con HTTPS. Ejemplo con Caddy (`Caddyfile`):

```
dominio.example {
    reverse_proxy 127.0.0.1:8000
}
```

Caddy no bufferiza `text/event-stream`, así que el SSE llega nodo a nodo, y reemplaza el `X-Forwarded-For` que mande el cliente (verificado: el límite de tasa responde 429 a la petición 31 aunque el cliente falsee la cabecera).

Con nginx usa `proxy_set_header X-Forwarded-For $remote_addr;` (**no** `$proxy_add_x_forwarded_for`: añade a la cabecera que envía el cliente y uvicorn toma la primera IP, así que cualquiera podría saltarse el límite de tasa inventando una IP; verificado) y desactiva el buffering en `/api/predict/stream` (`proxy_buffering off;`).

## Documentación

- Revisiones por fase: [docs/revision/](docs/revision/)
- Fuentes: [docs/fuentes.md](docs/fuentes.md)
- Decisiones: [docs/decisiones.md](docs/decisiones.md)

## Licencias de terceros

- Datos: `data/raw/heart.csv` es el [Heart Failure Prediction Dataset](https://www.kaggle.com/datasets/fedesoriano/heart-failure-prediction) (fedesoriano, Kaggle, 2021), publicado bajo [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/); contenidos © autores originales. Combina bases del repositorio UCI Heart Disease (Janosi, Steinbrunn, Pfisterer, Detrano, 1989).
- Fuentes tipográficas: Geist y Geist Mono (Vercel), [SIL Open Font License 1.1](https://openfontlicense.org), servidas desde `static/fonts/`.
