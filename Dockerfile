# The API and the worker (ADRs 6 and 23). Render passes every setting to the build too, secrets
# included, so never add an ARG: it could end up in the image.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS base

FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /bin/
# Without compiled files, starting takes much longer on a small host.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-install-project
COPY backend/src src
RUN uv sync --locked --no-editable

FROM base
# Python's own files come without compiled ones, and the user below could not save them.
RUN python -m compileall -q /usr/local/lib/python3.13 && useradd --no-create-home coverlane
COPY --from=build /app/.venv /app/.venv
WORKDIR /app
# Supabase's own certificate authority. Computers do not know it. It is public.
COPY backend/supabase-ca.crt .
ENV PATH=/app/.venv/bin:$PATH PORT=10000 PGSSLROOTCERT=/app/supabase-ca.crt
USER coverlane
CMD ["python", "-m", "coverlane.supervisor"]
