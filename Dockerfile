FROM python:3.8-alpine

WORKDIR /app

COPY requirements.txt requirements.txt

RUN apk update && apk add libpq-dev build-base libpq musl-locales musl-locales-lang

# Russian UTF-8 locale. Timezone stays UTC: scheduling logic relies on it.
ENV LANG=ru_RU.UTF-8 \
    LANGUAGE=ru_RU:ru \
    LC_ALL=ru_RU.UTF-8 \
    MUSL_LOCPATH=/usr/share/i18n/locales/musl
RUN pip install -r requirements.txt 

COPY ./bot ./bot
COPY ./images ./images
COPY ./miniapp ./miniapp
COPY .env .env
COPY ./main.sh ./main.sh
COPY ./init.sql ./init.sql

ENV DATABASE_URL=$DATABASE_URL
ENV TELEGRAM_TOKEN=$TELEGRAM_TOKEN

ENTRYPOINT ["./main.sh"]

