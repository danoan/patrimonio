# One image for every part of the application; docker-compose.yml picks what each
# container runs. The `patrimonio` command line is available in it too.
FROM python:3.12-slim

# poppler-utils and tesseract read the payslips.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl poppler-utils tesseract-ocr tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*

COPY packages/ /src/packages/
RUN pip install --no-cache-dir \
        /src/packages/core \
        /src/packages/connectors \
        /src/packages/web-api \
        /src/packages/web-client \
        /src/packages/mcp-server \
        /src/packages/cli \
    && rm -rf /src

RUN useradd --create-home --uid 1000 app
USER app
# Not the home of that user: it is closed to others, and a container may run as another one.
WORKDIR /
