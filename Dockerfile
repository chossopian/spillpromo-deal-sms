# Webhook service for Dokploy (build type: Dockerfile). Stdlib only,
# no build step, no dependencies to install.
FROM python:3.12-slim
WORKDIR /app
COPY . /app
EXPOSE 80
CMD ["python3", "server.py"]
