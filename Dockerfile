FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY pytest.ini .
COPY src ./src
COPY tests ./tests
COPY data ./data
CMD ["python", "-m", "bond_engine", "--input", "data/sample_bonds.json", "--output", "out/results.json"]
