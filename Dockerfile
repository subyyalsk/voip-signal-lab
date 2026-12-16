FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production DATA_DIR=/var/lib/service
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN mkdir -p /var/lib/service && chown 10001:10001 /var/lib/service
COPY . /srv
USER 10001:10001
EXPOSE 8114
HEALTHCHECK --interval=10s --timeout=5s --retries=4 --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8114/healthz',timeout=3)" 
CMD ["python", "app.py"]
