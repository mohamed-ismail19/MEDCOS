FROM python:3.12-slim
# Tesseract does the OCR
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# run.py reads $PORT (Render, Railway and Hugging Face set it)
CMD ["python", "run.py"]
