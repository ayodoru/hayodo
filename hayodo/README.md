# Home Assistant Add-on: Ayodo

[![Установить аддон в Home Assistant](https://my.home-assistant.io/badges/supervisor_addon.svg)](https://my.home-assistant.io/redirect/supervisor_addon/?repository_url=https%3A%2F%2Fgit%40git.sourcecraft.dev%2Fayodo%2Fhayodo.git&addon=b584b2dd_hayodo)

![Supports aarch64 Architecture][aarch64-shield]
![Supports amd64 Architecture][amd64-shield]
![Supports armhf Architecture][armhf-shield]
![Supports armv7 Architecture][armv7-shield]
![Supports i386 Architecture][i386-shield]

Ayodo дает удаленный доступ к Home Assistant через защищенный туннель и домен `ayodo.ru`.
Аддон выпускает SSL-сертификат Let's Encrypt прямо на вашем Home Assistant, подключает его к локальному экземпляру HA и помогает открыть умный дом снаружи без ручной настройки проброса портов.

Для работы нужен аккаунт Ayodo, дом в [личном кабинете](https://my.ayodo.ru) и токен подключения.

## Возможности

- Защищенный внешний доступ к Home Assistant через домен Ayodo.
- Выпуск и автоматическое обновление сертификата Let's Encrypt.
- Поддержка пользовательского домена через CNAME.
- Веб-интерфейс внутри Home Assistant: статус доступа, сертификат и последние события.
- Готовая конфигурация для стандартного Home Assistant add-on.
- Отдельный standalone-вариант для Home Assistant Container через Docker Compose.

## Как это работает

1. В личном кабинете Ayodo создается дом и выдается токен подключения.
2. Аддон подключается к Ayodo и поднимает защищенный туннель до локального Home Assistant.
3. Let's Encrypt выпускает сертификат для домена Ayodo и, при необходимости, для вашего собственного домена.
4. Home Assistant становится доступен по стабильному HTTPS-адресу из внешней сети.

## Быстрый старт

1. Зарегистрируйтесь в [Ayodo](https://my.ayodo.ru), создайте дом и скопируйте токен.
2. Установите аддон в Home Assistant по кнопке выше.
3. Заполните настройки аддона, запустите его и дождитесь выпуска сертификата.
4. Завершите подключение сертификата по инструкции из документации.

Подробные шаги установки, настройки домена и параметры аддона описаны в [документации](DOCS.md).

## Кому подходит

Ayodo будет полезен, если Home Assistant установлен дома, но нужен доступ из внешней сети: с телефона, из другого города, для членов семьи или для интеграций, которым нужен стабильный HTTPS-адрес.

Аддон рассчитан на Home Assistant с Supervisor. Если вы используете Home Assistant Container через Docker Compose, смотрите standalone-образ: пример находится в [`docker/compose.yaml`](../docker/compose.yaml), описание - в [`docker/README.md`](../docker/README.md).

## Личный кабинет

В [личном кабинете Ayodo](https://my.ayodo.ru) создается дом, выдается токен подключения и отображается домен, через который будет работать внешний доступ.

<p align="center">
  <img src="https://ayodo.ru/ayo-doc/create-home.jpg" alt="Создать дом в личном кабинете" width="500">
</p>

После создания дома выберите подходящий тариф и задайте понятное название. Оно будет отображаться в списке домов и на странице подключения.

<p align="center">
  <img src="https://ayodo.ru/ayo-doc/create-home-start-plan.jpg" alt="Выбор тарифа и название дома" width="500">
</p>

Когда дом создан, в карточке появится внешний адрес и статус подключения. Эти данные используются дальше при настройке аддона в Home Assistant.

<p align="center">
  <img src="https://ayodo.ru/ayo-doc/home-created-redacted.jpg" alt="Созданный дом в личном кабинете" width="500">
</p>

На странице дома можно включить или отключить подключение, скопировать внешний адрес и токен для настройки аддона.

<p align="center">
  <img src="https://ayodo.ru/ayo-doc/home-details-raw.jpg" alt="Страница дома с токеном подключения" width="500">
</p>

Если вы используете собственный домен, сначала настройте CNAME на домен Ayodo, а затем укажите его в параметре `external_domain`. Аддон добавит домен в сертификат и будет использовать его вместе с основным адресом Ayodo.

## Помощь

- Инструкция по установке и настройке: [DOCS.md](DOCS.md).
- Standalone-запуск без Supervisor: [docker/README.md](../docker/README.md).
- Сайт проекта: [ayodo.ru](https://ayodo.ru).
- Личный кабинет: [my.ayodo.ru](https://my.ayodo.ru).

## Примечание

Ayodo add-on использует сертификаты Let's Encrypt и хранит рабочие файлы аддона локально в Home Assistant.
После включения SSL локальный адрес Home Assistant также нужно открывать через `https`.

[aarch64-shield]: https://img.shields.io/badge/aarch64-yes-green.svg
[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
[armhf-shield]: https://img.shields.io/badge/armhf-yes-green.svg
[armv7-shield]: https://img.shields.io/badge/armv7-yes-green.svg
[i386-shield]: https://img.shields.io/badge/i386-yes-green.svg
