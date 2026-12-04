FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY pytest.ini .
COPY src ./src
COPY tests ./tests
COPY data ./data
CMD ["python", "-m", "bond_engine", "--input", "data/sample_bonds.json", "--output", "out/results.json"]
