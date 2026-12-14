# Build context la THU MUC GOC cua repo (can ca libs/common).
#   docker build -f services/circulation-service/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Layer dependency dat truoc layer code: sua code khong lam mat cache cai dat.
COPY services/circulation-service/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# --no-deps: requirements.txt da pin day du. Khong de viec cai common keo
# ve phien ban khac voi ban da pin.
COPY libs/common /opt/library-common
RUN pip install --no-deps /opt/library-common

COPY services/circulation-service/app ./app

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
