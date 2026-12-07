FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DB_PATH=/data/sistema_v4.db
RUN mkdir -p /data/uploads
EXPOSE 8000
# Na primeira subida, copia o banco atual para o volume se ainda não existir
CMD ["sh", "-c", "[ -f \"$DB_PATH\" ] || [ ! -f /app/sistema_v4.db ] || cp /app/sistema_v4.db \"$DB_PATH\"; exec gunicorn -w 2 --threads 8 --timeout 180 -b 0.0.0.0:8000 app:app"]
