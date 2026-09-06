FROM python:3.12-slim

WORKDIR /app

# 先复制依赖清单与源码，再安装（packages.find 需要 apps/ 与 packages/ 目录在场）
COPY pyproject.toml ./
COPY packages ./packages
COPY apps ./apps
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

EXPOSE 8000

CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
