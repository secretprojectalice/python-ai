# Learner code runs here. Stub: libraries get pinned in step 2.
FROM python:3.12-slim

RUN useradd --create-home --uid 10001 learner
WORKDIR /workspace
RUN chown learner:learner /workspace

# TODO(step 2): COPY requirements.lock + pip install (anthropic, pydantic, httpx, pytest, ...)

USER learner
CMD ["sleep", "infinity"]
