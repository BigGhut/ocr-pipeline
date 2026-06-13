FROM paddlepaddle/paddle:3.3.1-gpu-cuda12.6-cudnn9.5

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY services/gpu_worker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    --extra-index-url https://download.pytorch.org/whl/cu126

COPY shared/ shared/
COPY services/ services/

ENV PYTHONPATH=/app

CMD ["python", "-m", "services.gpu_worker.app.main"]
