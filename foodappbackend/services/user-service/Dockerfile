FROM python:3.12-slim

WORKDIR /app

# Copy requirements from correct path
COPY services/user-service/requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared utils
COPY shared/ ./shared/

# Copy service code
COPY services/user-service/ .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
