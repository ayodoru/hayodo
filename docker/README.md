# Ayodo для Home Assistant Docker Compose

Этот вариант предназначен для Home Assistant Container, установленного через Docker Engine и `docker compose`.

## Быстрый старт

1. Создайте `.env` рядом с `compose.yaml`:

   ```env
   AYODO_TOKEN=your_ayodo_token
   AYODO_EMAIL=you@example.com
   AYODO_EXTERNAL_DOMAIN=
   AYODO_ACCEPT_TERMS=true
   ```

2. Запустите сервисы:

   ```sh
   docker compose up -d
   ```

3. После выпуска сертификата добавьте в `configuration.yaml` Home Assistant:

   ```yaml
   http:
     ssl_certificate: /config/ssl/fullchain.pem
     ssl_key: /config/ssl/privkey.pem
   ```

4. Перезапустите Home Assistant.

## Volumes

- `./ayodo:/data` хранит SSH-ключи, состояние туннеля, события и рабочие файлы Let's Encrypt.
- `./config/ssl:/ssl` получает `fullchain.pem` и `privkey.pem`; в контейнере Home Assistant эти файлы доступны как `/config/ssl/fullchain.pem` и `/config/ssl/privkey.pem`.

По умолчанию Ayodo подключается к Home Assistant по `127.0.0.1:8123`, потому что оба сервиса работают с `network_mode: host`, как в официальной Docker Compose инструкции Home Assistant.
