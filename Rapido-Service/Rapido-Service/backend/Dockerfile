FROM python:3.13-slim
WORKDIR /app
COPY app.py .
RUN useradd --system --uid 10001 appuser
USER 10001
ENV PYTHONUNBUFFERED=1 PORT=5000
EXPOSE 5000
CMD ["python", "app.py"]
