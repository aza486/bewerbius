FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tzdata && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home appuser && mkdir -p /app/data/templates && chown -R appuser:appuser /app/data
COPY pdf_engine.py server.py editor.py profiles.py applications.py cli.py ./
COPY web ./web
USER appuser
ENV TEMPLATE_DIR=/app/data/templates PYTHONDONTWRITEBYTECODE=1
EXPOSE 8020
CMD ["uvicorn","server:app","--host","0.0.0.0","--port","8020"]
