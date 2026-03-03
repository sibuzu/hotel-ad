# Use Python 3.12 slim image (lightweight, no GPU needed)
FROM python:3.12-slim

# Set non-interactive installation
ENV DEBIAN_FRONTEND=noninteractive

# Install minimal system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy docker-specific requirements first to leverage Docker layer cache
COPY docker/hotel-ad/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy only needed application code
COPY web/ ./web/
COPY suggest_hotel.py .
COPY data/regions/ ./data/regions/

# Expose port
EXPOSE 8000

# Run command
CMD ["uvicorn", "web.main:app", "--host", "0.0.0.0", "--port", "8000"]
