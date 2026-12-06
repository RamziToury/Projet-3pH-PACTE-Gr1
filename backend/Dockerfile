# Contexte de build = racine du dépôt (voir docker-compose.yml)
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY data data
COPY ml ml
COPY backend backend
# Génère les données et entraîne les modèles si ce n'est pas déjà fait
RUN test -f data/processed/parcelles.json || python data/generate_bushland.py
RUN test -f ml/artefacts/stress.joblib || python ml/train.py
WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
