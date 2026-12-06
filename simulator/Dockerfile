FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir pandas requests
COPY simulator simulator
CMD ["python", "simulator/simulateur.py"]
