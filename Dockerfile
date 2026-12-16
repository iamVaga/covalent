FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data MODE=research OUTBOUND=off PORT=8000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10100 --create-home covalent && mkdir /data && chown covalent /data
COPY professional.py discovery.py scanner.py catalog.py exports.py app.py providers.py engine.py schema.sql integrations.py live.py research.py market.py routes.py storage.py ./
COPY static/ ./static/
USER covalent
EXPOSE 8000
CMD ["sh","-c","exec python -m uvicorn app:app --host 0.0.0.0 --port $PORT --no-access-log --no-proxy-headers"]

