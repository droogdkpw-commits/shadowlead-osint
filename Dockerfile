FROM python:3.11-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# One-click run: demo mode, 10 leads, exported to /app/leads.xlsx
ENTRYPOINT ["python", "-m", "shadowlead"]
CMD ["--demo", "--limit", "10", "--out", "leads.xlsx"]
