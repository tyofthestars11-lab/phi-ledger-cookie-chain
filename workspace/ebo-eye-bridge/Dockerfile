FROM python:3.11-slim

RUN pip install --no-cache-dir --retries 5 --timeout 60 \
        "agora-python-server-sdk==2.4.9" cryptography

ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/agora/agora_sdk
ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY bridge.py ebo_cloud.py ebo_sign.py phi_core.py phi_echo.py /app/

EXPOSE 8100
CMD ["python", "-u", "/app/bridge.py"]
