FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py schema.sql index.html app.js ./
USER 10001
CMD ["python", "resolve.py"]
