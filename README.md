# MEXC Futures Short Scanner

Асинхронный сервис для сканирования новых USDT-M perpetual контрактов на MEXC и отправки сигналов в Telegram.

## Запуск

```bash
docker compose up --build
```

Параметры Telegram можно передать через переменные окружения:

```bash
export TELEGRAM_TOKEN=...
export TELEGRAM_CHAT_ID=...
```

Конфигурация в `config.yml`. Используйте `CONFIG_PATH` для переопределения пути к конфигу.

## Эндпоинты

- `GET /health`
- `GET /status`
- `GET /signals/recent`

## Тесты

```bash
pytest
```
