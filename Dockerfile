FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /code
COPY code/requirements.txt /code/
RUN pip install -r requirements.txt