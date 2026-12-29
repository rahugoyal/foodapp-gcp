FROM python:3.12-slim

WORKDIR /app

COPY services/notification-service/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY services/notification-service/ .

EXPOSE 8008

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8008"]
