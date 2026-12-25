# Immagine della Lambda giornaliera (x86). Dalla radice del repository:
#   docker build -f infra/lambda/Dockerfile --build-arg TCO_COMMIT=$(git rev-parse HEAD) -t tco .
FROM python:3.12-slim
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never UV_SYSTEM_CERTS=1 UV_NO_CACHE=1 \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt
# Il secret `ca` serve solo dietro un proxy che firma con un proprio certificato.
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt,required=false \
    pip install --no-cache-dir uv==0.11.32
WORKDIR /opt/tco
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt,required=false \
    uv sync --locked --no-dev --group lambda --no-install-project --compile-bytecode
# Estensione S3 di DuckDB: su Lambda non si scarica nulla a ogni avvio.
COPY infra/lambda/estensioni.py /opt/lambda/
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt,required=false \
    mkdir -p /opt/casa && HOME=/opt/casa /opt/venv/bin/python /opt/lambda/estensioni.py
COPY infra/lambda/dbt /opt/venv/bin/dbt
COPY src ./src
COPY dbt ./dbt
COPY scripts ./scripts
COPY docs/guida-query.md ./docs/
COPY esempi/scenari.csv ./esempi/
COPY infra/lambda/handler.py /opt/lambda/
ARG TCO_COMMIT=sconosciuto
ENV PYTHONPATH=/opt/lambda:/opt/tco/src UV_NO_SYNC=1 UV_NO_CACHE=0 TCO_COMMIT=$TCO_COMMIT
ENTRYPOINT ["/opt/venv/bin/python", "-m", "awslambdaric"]
CMD ["handler.handler"]
