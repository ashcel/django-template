FROM mcr.microsoft.com/devcontainers/python:0-3.11

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# System libraries needed by the app itself (python-magic, ffmpy).
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends \
        libmagic1 \
        ffmpeg \
    && apt-get clean -y && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# [Optional] If your requirements rarely change, uncomment this section to bake
# them into the image instead of relying on postCreateCommand.
# COPY requirements.txt requirements-dev.txt /tmp/pip-tmp/
# RUN pip3 --disable-pip-version-check --no-cache-dir install \
#     -r /tmp/pip-tmp/requirements.txt -r /tmp/pip-tmp/requirements-dev.txt \
#    && rm -rf /tmp/pip-tmp
