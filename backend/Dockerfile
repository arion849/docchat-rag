FROM python:3.12-slim

RUN useradd -m -u 1000 appuser
USER appuser
ENV HOME=/home/appuser \
    PATH=/home/appuser/.local/bin:$PATH
WORKDIR $HOME/app

COPY --chown=appuser requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the ~80MB ONNX MiniLM embedding model into the image (caches to
# ~/.cache/chroma/) so deploys never stall on a first-request download.
RUN python -c "from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2; ONNXMiniLM_L6_V2()(['warmup'])"

COPY --chown=appuser . .

EXPOSE 8000
# Railway's edge sets X-Real-IP itself, so visitors can't forge it to dodge the
# rate limits. Unset this if the container is exposed without such a proxy.
ENV CLIENT_IP_HEADER=x-real-ip
# Shell form so Railway's $PORT is expanded.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
