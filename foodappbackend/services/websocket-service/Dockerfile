FROM python:3.12-slim

WORKDIR /app

COPY services/websocket-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/websocket-service/ .

EXPOSE 8007

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8007"]
