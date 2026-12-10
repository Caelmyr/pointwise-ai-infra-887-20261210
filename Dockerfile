FROM python:3.11-slim
ENV PYTHONPATH=/studio/src PYTHONDONTWRITEBYTECODE=1
WORKDIR /studio
COPY . /studio
EXPOSE 8080
CMD ["python3", "-m", "turntable", "--journal", "/ledger/reels.json", "serve", "--bind", "0.0.0.0"]
