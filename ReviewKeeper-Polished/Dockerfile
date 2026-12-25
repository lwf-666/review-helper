FROM python:3.12-slim
WORKDIR /app
COPY app.py deploy.py index.html ./
ENV PYTHONUNBUFFERED=1 PORT=8000
EXPOSE 8000
CMD ["python", "deploy.py"]
