FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 10001 appuser && mkdir -p /data && chown -R appuser /app /data
USER 10001
ENV DEBUG=false DATABASE_URL=sqlite:////data/ebs_math.db
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
