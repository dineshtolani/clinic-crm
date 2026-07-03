FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn pydantic asyncpg python-jose[cryptography] httpx
COPY services/shared/ /app/shared/
COPY services/patient-management/src/ /app/
EXPOSE 8003
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
