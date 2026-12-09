# Etapa 1: compila el CSS (Tailwind). Node no llega a la imagen final.
FROM node:22-slim AS css
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY static/src static/src
COPY static/index.html static/app.js static/
RUN npm run build:css

FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py train.py retrain.py export_feedback.py ./
COPY static/ static/
RUN rm -rf static/src  # la fuente del CSS no se sirve en producción
COPY --from=css /build/static/app.css static/app.css
COPY models/ models/
COPY data/raw/ data/raw/
# uid 1000 = usuario habitual del VPS, para que coincida con los volumenes montados
RUN useradd --uid 1000 --create-home app && chown -R app:app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/model', timeout=4)"
# 1 worker: el rate limit vive en memoria. forwarded-allow-ips="*" es seguro SOLO porque el
# puerto no es publico (127.0.0.1 en docker-compose.yml, red interna en docker-compose.prod.yml)
# y el reverse proxy reemplaza X-Forwarded-For con la IP real del cliente.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=*"]
