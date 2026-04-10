FROM python:3.10-slim

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the scripts
COPY convert_with_gemini.py .

# Expose the API port
EXPOSE 5001

CMD ["python", "-u", "convert_with_gemini.py"]

