FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/api ./services/api
ENV PYTHONPATH=/app/services/api
CMD ["uvicorn", "faultline.main:app", "--host", "0.0.0.0", "--port", "8000"]
