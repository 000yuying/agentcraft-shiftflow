# ShiftFlow 映像：從 Repo 根目錄建置（後端需要提供 frontend/ 的頁面與 Vue 檔）。
FROM node:22-alpine AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --omit=dev

FROM python:3.12-slim
WORKDIR /app/backend
COPY backend/requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY backend/app app
COPY backend/alembic.ini .
COPY backend/migrations migrations
COPY backend/scripts scripts
COPY frontend/*.html frontend/*.js frontend/*.css /app/frontend/
COPY frontend/fonts /app/frontend/fonts
COPY --from=frontend /src/frontend/node_modules/vue/dist/vue.esm-browser.prod.js /app/frontend/node_modules/vue/dist/
# 帳號、工作區與已保存班表都在 SQLite；/data 掛具名 volume 保存。
RUN install -d -o 10001 -g 10001 -m 700 /data
ENV SHIFTFLOW_AUTH_DB=/data/auth.sqlite3 \
    SHIFTFLOW_ENV=production \
    APP_HOST=0.0.0.0 \
    PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8110
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('APP_PORT', '8110'), timeout=3)"]
CMD ["python", "scripts/serve.py"]
