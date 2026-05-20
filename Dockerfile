FROM python:3.11-slim

LABEL maintainer="StockLite"
LABEL description="StockLite 轻舟 — AI 驱动的智能股票仪表盘"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    xclip \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directory for SQLite persistence
RUN mkdir -p /app/data

# Streamlit configuration
RUN mkdir -p /root/.streamlit
RUN echo '[server]\n\
maxUploadSize = 10\n\
enableXsrfProtection = true\n\
enableCORS = false\n\
runOnSave = false\n\
headless = true\n\
\n\
[browser]\n\
gatherUsageStats = false\n\
serverAddress = "0.0.0.0"\n\
\n\
[theme]\n\
base = "dark"\n\
primaryColor = "#26A69A"\n\
backgroundColor = "#0a0a0f"\n\
secondaryBackgroundColor = "#111119"\n\
textColor = "#ffffff"\n\
font = "sans serif"\n\
' > /root/.streamlit/config.toml

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
