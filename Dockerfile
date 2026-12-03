FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY trading_bot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire trading_bot folder
COPY trading_bot/ ./trading_bot/

# Run the engine
CMD ["python", "trading_bot/main.py"]
