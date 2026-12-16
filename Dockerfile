FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10100 --create-home covalent && mkdir /data && chown covalent /data
COPY app.py providers.py engine.py schema.sql ./
COPY static/ ./static/
USER covalent
VOLUME ["/data"]
EXPOSE 8000
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
