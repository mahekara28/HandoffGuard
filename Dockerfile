FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py server.py review.py release_check.py eval_cases.py storage.py cloud_services.py ./
COPY static/ ./static/
RUN useradd --system --uid 10001 --create-home appuser \
    && chown -R appuser:appuser /app
USER 10001
ENV HANDOFF_DB=/tmp/reviews.sqlite
CMD ["python", "app.py"]
