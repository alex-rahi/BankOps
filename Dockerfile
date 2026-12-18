FROM python:3.14-slim

WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/services/common:/srv/services/auth:/srv/services/accounts:/srv/services/transactions:/srv/services/transfers:/srv/services/notifications:/srv/services/audit:/srv/services/gateway:/srv/services/ops

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services services
COPY dashboard dashboard
COPY ops ops

EXPOSE 8000
CMD ["sh", "-c", "uvicorn ${SERVICE_MODULE:-gateway_service.main:app} --host 0.0.0.0 --port 8000"]
