FROM python:3.12-slim

ARG VERSION=0.1.0
LABEL org.opencontainers.image.title="intune-endpoint-ux-exporter" \
      org.opencontainers.image.description="Prometheus exporter for Microsoft Intune Endpoint Analytics UX metrics" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.source="https://hub.docker.com/repository/docker/muravsky/intune-endpoint-ux-exporter" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY pyproject.toml README.md LICENSE ./

EXPOSE 9105

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9105/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9105"]