# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Container image for the Wattline API evaluation build, simulated telemetry only.
# Connections: Runs src/wattline/api.py; dashboard in web/ is served as static files separately.
FROM python:3.12-slim
WORKDIR /app
COPY src/ src/
ENV PYTHONPATH=/app/src
EXPOSE 8080
USER nobody
CMD ["python3", "-m", "wattline.api"]
