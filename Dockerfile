FROM python:3.12-slim
WORKDIR /app
COPY *.py *.json ./
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001
RUN python -m unittest && python evaluate.py
ENTRYPOINT ["python", "assistant.py"]
CMD ["How slow is Pearl?"]
