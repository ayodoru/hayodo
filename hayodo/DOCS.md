# Документация аддона Ayodo для Home Assistant

## Описание

Аддон Ayodo создает защищенный туннель к вашему Home Assistant, позволяя получить к нему доступ через домен ayodo.ru с использованием SSL-сертификата Let's Encrypt.

## Установка

Добавьте репозиторий и установите аддон в ваш Home Assistant.

### Добавление репозитория

Для добавления репозитория:

1. Нажмите на кнопку и перейдите в ваш Home Assistant по локальному адресу.

   [![Установить аддон в Home Assistant](https://my.home-assistant.io/badges/supervisor_addon.svg)](https://my.home-assistant.io/redirect/supervisor_addon/?repository_url=https%3A%2F%2Fgit%40git.sourcecraft.dev%2Fayodo%2Fhayodo.git&addon=b584b2dd_hayodo)

2. Далее нажмите `Добавить` (`Add`)

   ![img.png](https://ayodo.ru/ayo-doc/add-repo-auto.png)

3. Далее `Установить` (`Install`)

Если не получается автоматически через кнопку, то добавьте репозиторий вручную:
1. Перейдите в раздел `Настройки > Приложения` в вашем Home Assistant.
2. Нажмите на кнопку в правом нижнем углу `Установить приложение`
3. Нажмите на три точки `⋮` и там на `Репозитории`

   ![img.png](https://ayodo.ru/ayo-doc/add-repo-menu.png)

4. На английском языке `Settings > Apps > Install app > ⋮ > Repositories`
5. В правом нижнем углу нажмите `+ Добавить`
6. В поле `URL-адрес` вставьте URL репозитория: `https://git@git.sourcecraft.dev/ayodo/hayodo.git`

   ![img.png](https://ayodo.ru/ayo-doc/add-repo-button.png)

7. Нажмите на кнопку `Добавить`

### Установка аддона

1. Найдите "Ayodo add-on" в `Настройки > Приложения` (`Settings > Apps`) и нажмите на него.
2. Нажмите `Установить` (`Install`) для установки аддона.

## Конфигурация

После установки аддона перейдите на вкладку `Configuration` (Конфигурация) и заполните необходимые параметры:
1. Укажите `token` дома из личного кабинета Ayodo.
2. Укажите `email`, с которым регистрировались в Ayodo.
3. При необходимости укажите `external_domain` — пользовательский внешний домен, который будет добавлен как синоним.
4. Перед добавлением `external_domain` создайте для него DNS-запись CNAME, указывающую на домен Ayodo, выданный для вашего дома.
5. Установите флажок `accept_terms` принятия условий Let's Encrypt, если хотите автоматически сгенерировать SSL-сертификат.

Остальные параметры можно оставить по умолчанию.
Подробнее все параметры описаны ниже.

### Пользовательский домен

Если вы хотите открывать Home Assistant по своему доменному имени, сначала подготовьте DNS-запись у провайдера, который обслуживает ваш домен.

После создания дома в личном кабинете Ayodo для него выдается основной домен Ayodo. Для вашего пользовательского имени нужно создать запись типа `CNAME`, которая указывает на этот выданный домен Ayodo.

Например, если в личном кабинете Ayodo для дома указан домен `example.ayodo.ru`, а вы хотите использовать `home.example.com`, создайте DNS-запись:

```text
home.example.com.  CNAME  example.ayodo.ru.
```

Только после этого укажите `home.example.com` в параметре `external_domain`. Аддон добавит этот домен как синоним, включит его в сертификат Let's Encrypt и будет использовать вместе с основным доменом Ayodo.

## Параметры

### Основные параметры

| Параметр          | Тип      | Обязательный                                              | Описание                                                                           |
|-------------------|----------|-----------------------------------------------------------|------------------------------------------------------------------------------------|
| `token`           | string   | Да                                                        | Токен доступа к сервису Ayodo (можно скопировать в личном кабинете Ayodo)          |
| `email`           | string   | Да                                                        | Email для регистрации в Let's Encrypt                                              |
| `external_domain` | string   | Нет                                                       | Пользовательский внешний домен; передается как синоним и добавляется в сертификат после настройки CNAME |
| `accept_terms`    | boolean  | Да (если хотите автоматичеки сгенерировать SSL-сертификат | Принятие условий использования Let's Encrypt                                       |
| `local_host`      | string   | Нет (по умолчанию: "homeassistant.local")                 | Локальный хост для туннелирования                                                  |
| `local_port`      | integer  | Нет (по умолчанию: 8123)                                  | Локальный порт для туннелирования                                                  |

### Параметры Let's Encrypt

| Параметр                  | Тип     | Обязательный                        | Описание                                                                               |
|---------------------------|---------|-------------------------------------|----------------------------------------------------------------------------------------|
| `lets_encrypt.algo`       | string  | Нет (по умолчанию: "secp384r1")     | Алгоритм шифрования (возможные значения: "rsa", "prime256v1", "secp384r1")             |
| `lets_encrypt.certfile`   | string  | Нет (по умолчанию: "fullchain.pem") | Имя файла сертификата                                                                  |
| `lets_encrypt.keyfile`    | string  | Нет (по умолчанию: "privkey.pem")   | Имя файла приватного ключа                                                             |
| `lets_encrypt.renew_days` | integer | Нет (по умолчанию: 30)              | Количество дней до истечения срока действия сертификата для автоматического обновления |

## Настройка

1. После настройки параметров нажмите "Save".
2. Перейдите на вкладку "Info" (Информация) и нажмите "Start" (Запустить) для запуска аддона.
3. После старта аддон автоматически автоматически сгенерирует SSL-сертификат от Let's Encrypt и создаст туннель к вашему Home Assistant.
4. Далее нужно настроить конфигурацию Home Assistant для подключения через SSL-сертификат.

### Конфигурация Home Assistant

В файл `configuration.yaml` в раздел `http` нужно добавить следующие строки:

```yaml
http:
  ssl_certificate: /ssl/fullchain.pem
  ssl_key: /ssl/privkey.pem
```
Если раздела `http` нет, нужно его добавить.
Редактировать `configuration.yaml` можно с помощью аддона File Editor [Настройки → Дополнения](https://my.home-assistant.io/create-link/?redirect=supervisor_store).

Для активации SSL-сертификата нужно перезапустить Home Assistant.
Если сертификат был перевыпущен, например после добавления или изменения `external_domain`, Home Assistant также нужно перезапустить: сертификат читается при старте и без перезапуска может продолжать отдаваться старая версия.

## **!!! ВНИМАНИЕ !!!**

После перезапуска для доступа к Home Assistant по локальному адресу нужно использовать `https` протокол.
Т.е. в строке браузера нужно поменять `http` на `https` - `https://homeassistant.local:8123`.
После этого нужно разрешить доступ по непроверенному для локального адреса сертификату.

Но сертификат действителен для внешнего адреса. По нему можно будет настроить доступ к Home Assistant из внешней сети.

## Веб-интерфейс

На вкладке "Ayodo" можно увидеть статус доступа, срок действия сертификата и последние события аддона.

## Home Assistant Docker Compose

Если Home Assistant установлен как Home Assistant Container через Docker Compose, add-on недоступен, потому что в этом типе установки нет Supervisor и приложений. Для такого сценария используется отдельный Docker-образ Ayodo, который запускается как соседний сервис.

Пример `compose.yaml` находится в [`docker/compose.yaml`](/docker/compose.yaml). Он следует официальной схеме Home Assistant Container: `ghcr.io/home-assistant/home-assistant:stable`, bind mount конфигурации в `/config`, `privileged: true`, `restart: unless-stopped` и `network_mode: host`.

Минимальный пример:

```yaml
services:
  homeassistant:
    container_name: homeassistant
    image: ghcr.io/home-assistant/home-assistant:stable
    volumes:
      - ./config:/config
      - /etc/localtime:/etc/localtime:ro
      - /run/dbus:/run/dbus:ro
    restart: unless-stopped
    privileged: true
    network_mode: host
    environment:
      TZ: Europe/Moscow

  ayodo:
    container_name: ayodo
    image: ghcr.io/ayodo/hayodo-docker:${AYODO_IMAGE_TAG:-0.8.0}
    restart: unless-stopped
    network_mode: host
    depends_on:
      - homeassistant
    environment:
      TOKEN: ${AYODO_TOKEN}
      EMAIL: ${AYODO_EMAIL}
      EXTERNAL_DOMAIN: ${AYODO_EXTERNAL_DOMAIN:-}
      ACCEPT_TERMS: "true"
      LOCAL_HOST: 127.0.0.1
      LOCAL_PORT: 8123
    volumes:
      - ./ayodo:/data
      - ./config/ssl:/ssl
```

Рекомендуется хранить значения в `.env` рядом с `compose.yaml`:

```env
AYODO_TOKEN=your_ayodo_token
AYODO_EMAIL=you@example.com
AYODO_EXTERNAL_DOMAIN=
AYODO_IMAGE_TAG=0.8.0
```

После выпуска сертификата добавьте в `configuration.yaml` Home Assistant:

```yaml
http:
  ssl_certificate: /config/ssl/fullchain.pem
  ssl_key: /config/ssl/privkey.pem
```

Затем перезапустите Home Assistant. Внешний доступ будет работать через домен Ayodo, а локальный доступ после включения TLS - через `https://<host>:8123`.

Standalone-контейнер использует следующие volumes:

| Volume              | Назначение                                                                 |
|---------------------|----------------------------------------------------------------------------|
| `./ayodo:/data`     | SSH-ключи, состояние туннеля, события, рабочие файлы Let's Encrypt         |
| `./config/ssl:/ssl` | Сертификат и ключ, которые Home Assistant видит как `/config/ssl/*.pem`    |

Веб-интерфейс Ayodo в Docker Compose по умолчанию слушает только
`http://127.0.0.1:8099`. Если нужен доступ с другого компьютера, публикуйте его
только за reverse proxy с собственной аутентификацией.

## Поддерживаемые архитектуры

![Supports aarch64 Architecture][aarch64-shield]
![Supports amd64 Architecture][amd64-shield]
![Supports armhf Architecture][armhf-shield]
![Supports armv7 Architecture][armv7-shield]
![Supports i386 Architecture][i386-shield]

[aarch64-shield]: https://img.shields.io/badge/aarch64-yes-green.svg
[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
[armhf-shield]: https://img.shields.io/badge/armhf-yes-green.svg
[armv7-shield]: https://img.shields.io/badge/armv7-yes-green.svg
[i386-shield]: https://img.shields.io/badge/i386-yes-green.svg
