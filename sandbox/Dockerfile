FROM python:3.12.3-slim-bookworm
WORKDIR /app
COPY app ./app
COPY frontend ./frontend
RUN useradd -m hna && chown -R hna /app
USER hna
ENV PORT=8080
EXPOSE 8080
CMD ["python3","-m","app.server"]
