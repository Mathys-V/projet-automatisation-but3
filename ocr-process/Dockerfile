FROM python:3.12-slim

WORKDIR /app

# libzbar0 requis par pyzbar pour le décodage QR / EAN13
RUN apt-get update && apt-get install -y --no-install-recommends \
    libzbar0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary :all: --require-hashes -r requirements.txt

COPY app/ ./app/

# Utilisateur non-root
RUN useradd --no-create-home --shell /bin/false appuser
USER appuser

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
