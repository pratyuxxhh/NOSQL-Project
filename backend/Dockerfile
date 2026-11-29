FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY fraudmesh.py api.py auth.py ./
ENV CYPHER_DIR=/app/cypher
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
