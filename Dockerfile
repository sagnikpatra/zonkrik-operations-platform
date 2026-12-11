FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /app
COPY app.py ./
COPY store.py ./
COPY web ./web
RUN useradd --uid 10001 --create-home demo && mkdir /data && chown demo:demo /data
USER demo
ENV OPS_DATA=/data OPS_BIND=0.0.0.0
EXPOSE 8788
HEALTHCHECK --interval=10s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8788/api/live')"
CMD ["python", "app.py"]
