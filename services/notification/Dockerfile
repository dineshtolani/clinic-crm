FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn pydantic asyncpg python-jose[cryptography] httpx
COPY services/shared/ /app/shared/
COPY services/notification/src/ /app/
EXPOSE 8006
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8006"]
