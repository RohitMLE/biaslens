FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ ./src/
COPY configs/ ./configs/
COPY run_api.py .

# Create outputs directory (model weights mounted or downloaded at runtime)
RUN mkdir -p outputs/best_model

# Copy thresholds (small file, safe to include)
COPY outputs/best_model/thresholds.json ./outputs/best_model/thresholds.json

# Expose port
EXPOSE 8080

# Run the API
CMD ["python3", "run_api.py", "--port", "8080", "--host", "0.0.0.0"]
