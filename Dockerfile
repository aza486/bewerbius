FROM python:3.13-slim
WORKDIR /app
COPY --chmod=0644 requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tzdata fonts-liberation fonts-dejavu-core fonts-dejavu-extra fonts-noto-core fonts-lato fonts-crosextra-carlito fonts-crosextra-caladea && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home appuser && mkdir -p /app/data/templates && chown -R appuser:appuser /app/data
COPY --chmod=0644 font_library.py pdf_engine.py server.py editor.py profiles.py applications.py resume_sections.py resumes.py cli.py ./
COPY web ./web
# Normalize copied application assets even when the host checkout uses umask 077.
RUN chmod -R a+rX /app/web && python -m compileall -q /app
USER appuser
ENV TEMPLATE_DIR=/app/data/templates PYTHONDONTWRITEBYTECODE=1
RUN python -c "from server import app; from font_library import font_key, exact_font; assert font_key('LiberationSans') == font_key('LiberationSans-Regular'); assert font_key('LiberationSans-Bold') != font_key('LiberationSans'); assert exact_font('LiberationSans','Bewerbung') is not None"
EXPOSE 8020
CMD ["uvicorn","server:app","--host","0.0.0.0","--port","8020"]
