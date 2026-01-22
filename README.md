# Mediaplan Parser (Google Sheets)

CLI-инструмент для парсинга медиапланов из Google Sheets по ссылке.

Инструмент предназначен для:
- формирования человеко-читаемого описания медиаплана для специалистов;
- получения технического JSON-вывода для использования в приложениях и автоматизации.

---

## Требования

- Python 3.9+
- Google Service Account
- Включённый Google Sheets API

---

## Установка

Клонируйте репозиторий и перейдите в папку проекта:

    git clone https://github.com/wunderinn3/mediaplan-parser.git
    cd mediaplan-parser

Создайте и активируйте виртуальное окружение:

    python3 -m venv .venv
    source .venv/bin/activate

Установите зависимости:

    pip install -r requirements.txt

---

## Настройка доступа к Google Sheets

Для работы скрипта требуется сервисный аккаунт Google.

1. Создайте Service Account в Google Cloud
2. Включите Google Sheets API
3. Скачайте файл ключа `service_account.json`
4. Предоставьте доступ к нужному Google Sheet email-адресу сервисного аккаунта
5. Укажите путь к ключу через переменную окружения:

    export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service_account.json

Файл `service_account.json` не должен храниться в репозитории.

---

## Использование

### Пользовательский вывод (для специалистов)

Формирует структурированный текст для постановки задач и ручной работы.

    python parse_mediaplan.py user --url "<GOOGLE_SHEETS_URL_WITH_GID>"

### Технический вывод (для приложения / дебага)

Возвращает JSON со структурированными данными, техническими метаданными и источниками.

    python parse_mediaplan.py app --url "<GOOGLE_SHEETS_URL_WITH_GID>"

---

## Формат поддерживаемых ссылок

Ссылка на Google Sheets должна содержать `gid` вкладки.

Пример формата:

    https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit?gid=<GID>#gid=<GID>

---

## Структура проекта

- parse_mediaplan.py — CLI-обёртка, точки входа `user` и `app`
- normalize_table_template.py — шаблонный парсер таблицы
- sheets_loader.py — загрузка данных из Google Sheets API
- gsheets_url.py — разбор Google Sheets URL и извлечение `spreadsheet_id` и `gid`

---

## Безопасность

- Не добавляйте `service_account.json` в репозиторий
- Используйте переменные окружения или менеджеры секретов
- Проверяйте `.gitignore` перед публикацией

---

## Лицензия

Проект распространяется без лицензии (по умолчанию).