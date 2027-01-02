# syntax=docker/dockerfile:1

# ApplyCraft back end (FastAPI).
# Build from the project root:  docker build -t applycraft-backend .

# ---------- Stage 1: install the Python packages ----------
FROM python:3.14-slim AS builder

# Put the packages in a virtual environment so stage 2 can copy one folder.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy only requirements.txt first. Docker reuses this slow step from its cache
# until requirements.txt changes, so editing the code does not reinstall packages.
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# ---------- Stage 2: the image that runs ----------
FROM python:3.14-slim AS runtime

# cv.py needs these fonts for names and text outside the Latin alphabet.
# DejaVu lacks some Urdu letters, so FreeFont covers those.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        fonts-dejavu-core fonts-dejavu-extra fonts-freefont-ttf \
    && rm -rf /var/lib/apt/lists/*

# PYTHONUNBUFFERED sends logs to "docker logs" straight away.
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Run as a normal user, not root. It can write only to data and outputs.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
    && mkdir -p /app/data /app/outputs \
    && chown app:app /app/data /app/outputs

COPY --from=builder /opt/venv /opt/venv
COPY backend/*.py /app/backend/

WORKDIR /app/backend
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]

# Keep one worker: storage.py protects the JSON files with a lock that only
# works inside a single process.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
