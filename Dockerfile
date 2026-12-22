FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY baseline.py triage.py test_triage.py trace.py resolve.py schema.sql test_resolve.py ./
USER 10001
CMD ["python", "resolve.py"]
