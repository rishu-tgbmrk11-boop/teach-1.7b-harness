# The sandbox image every `run` command executes in. Build once:
#   docker build -t harness-sandbox:1 .
FROM python:3.12-slim
RUN pip install --no-cache-dir "pytest==8.3.*" "numpy==2.1.*" "pandas==2.2.*"
WORKDIR /workspace
