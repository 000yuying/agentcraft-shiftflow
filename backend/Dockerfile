FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY app app
COPY alembic.ini .
COPY migrations migrations
USER 10001
COPY scripts scripts
CMD ["python", "scripts/serve.py"]
