FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    CRAWL4AI_NO_CLOUD_NOTICE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /usr/src/app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install chromium --with-deps \
    && crawl4ai-setup

COPY sources_config.json ./
COPY crawl_psb_notices.py ./
COPY sync_prepare.py ./
COPY sync_to_supabase.py ./
COPY alert_notify.py ./
COPY run_sync.py ./
COPY apify_entry.py ./

CMD ["python", "apify_entry.py"]
