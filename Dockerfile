FROM python:3.8-alpine

WORKDIR /app

COPY requirements.txt requirements.txt

RUN apk update && apk add libpq-dev build-base libpq
RUN pip install -r requirements.txt 

COPY ./bot ./bot
COPY ./images ./images
COPY .env .env
COPY ./main.sh ./main.sh
COPY ./init.sql ./init.sql

ENV DATABASE_URL=$DATABASE_URL
ENV TELEGRAM_TOKEN=$TELEGRAM_TOKEN

ENTRYPOINT ["./main.sh"]

