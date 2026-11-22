# runtime: the harness, viewer and preparer. Standard library only.
FROM python:3.14.10-slim-trixie AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY truman /app/truman
COPY tests /app/tests
USER 10001:10001
ENTRYPOINT ["python", "-m", "truman"]
CMD ["--help"]

# mwparserfromhell 0.7.2 publishes no Python 3.14 Linux wheel. Build its C tokenizer
# here so the image that runs it carries no compiler.
FROM python:3.14.10-slim-trixie AS wheels
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /wheels mwparserfromhell==0.7.2

# test: the full harness suite, which also imports the world engine and the
# trace-video tool. Versions match the rewrite and video extras in pyproject.toml.
FROM runtime AS test
USER root
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels \
    pip install --no-cache-dir --find-links=/wheels mwparserfromhell==0.7.2 lxml==6.1.3 pyyaml==6.0.4 pillow==13.0.0
COPY sandbox /app/sandbox
COPY tools/trace-video /app/tools/trace-video
USER 10001:10001
CMD ["test"]

# The default target stays the dependency-free runtime.
FROM runtime
