FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m fraudshield && mkdir -p /app/data /app/runtime && chown -R fraudshield:fraudshield /app
USER fraudshield
EXPOSE 8000 8501
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
