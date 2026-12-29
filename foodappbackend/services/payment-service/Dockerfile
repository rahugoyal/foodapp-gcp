FROM python:3.12-slim

WORKDIR /app

COPY services/payment-service/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY services/payment-service/ .

EXPOSE 8004

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]
