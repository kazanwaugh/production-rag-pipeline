FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/
ENV UV_LINK_MODE=copy PYTHONUNBUFFERED=1 RAG_CACHE_DIR=/app/.model-cache
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked
COPY src src
COPY docs docs
COPY data data
COPY tests tests
RUN groupadd --system stagesignal && useradd --system --create-home --gid stagesignal stagesignal \
    && mkdir -p /app/.model-cache && chown stagesignal:stagesignal /app/.model-cache
USER stagesignal
EXPOSE 8501
CMD ["/app/.venv/bin/python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
