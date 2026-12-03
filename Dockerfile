FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY engine/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire engine folder
COPY engine/ ./engine/

# Run the engine
CMD ["python", "-m", "engine.main"]
