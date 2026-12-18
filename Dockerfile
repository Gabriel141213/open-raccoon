FROM python:3.14-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy
RUN pip install --no-cache-dir "uv>=0.5" && useradd -u 10001 -m raccoon
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./

FROM base AS dev
RUN uv sync --frozen --no-install-project && chown -R 10001 /opt/venv
ENV PATH=/opt/venv/bin:$PATH

FROM base AS app
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev && chown -R 10001 /opt/venv
COPY frontend/dist ./frontend/dist
ENV PATH=/opt/venv/bin:$PATH
USER 10001
EXPOSE 8000
CMD ["open-raccoon"]
