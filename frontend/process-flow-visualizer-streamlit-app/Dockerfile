FROM python:3.12-slim

# Install uv system-wide
RUN pip install uv

# Set up work directory
WORKDIR /app

# Copy pyproject.toml and uv.lock, if present
COPY pyproject.toml uv.lock* ./

# Install dependencies via uv
RUN uv sync --frozen || uv sync

# Copy all application files
COPY . .

# Expose port 8080 (Cloud Run default)
EXPOSE 8080

# Run streamlit
CMD ["uv", "run", "streamlit", "run", "app.py", "--server.port", "8080", "--server.address", "0.0.0.0"]
