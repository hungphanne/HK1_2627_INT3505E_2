FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir flask==3.1.3 prometheus-flask-exporter==0.23.1 gunicorn==23.0.0
COPY app.py .
USER 65532:65532
EXPOSE 5000
# 1 worker + nhiều thread: tránh phải cấu hình multiprocess mode của prometheus_client
CMD ["gunicorn", "-b", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "app:app"]
