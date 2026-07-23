FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY detector.py .

# Cloud Run Jobs execute the container's entrypoint directly and exit when it finishes --
# no HTTP server needed here, unlike a Cloud Run *service*.
ENTRYPOINT ["python", "detector.py"]
