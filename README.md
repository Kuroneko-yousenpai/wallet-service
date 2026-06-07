# Wallet Service

Асинхронный REST API-сервис для управления балансом кошельков пользователей.

Сервис позволяет:
- пополнять и списывать средства с кошелька;
- получать текущий баланс кошелька;
- корректно обрабатывать параллельные запросы на изменение баланса одного кошелька.

## Запуск

```bash
docker compose up --build
```

Сервис доступен на `http://localhost:8000`.  
Документация API: `http://localhost:8000/docs`.

Для полного сброса окружения (включая данные БД):

```bash
docker compose down -v
docker compose up --build
```

## API

### Изменение баланса

```
POST /api/v1/wallets/{wallet_id}/operation
```

```json
{
  "operation_type": "DEPOSIT",
  "amount": "500.00"
}
```

`operation_type` — `DEPOSIT` (пополнение) или `WITHDRAW` (списание).  
`amount` — положительное число.

### Получение баланса

```
GET /api/v1/wallets/{wallet_id}
```

Возвращает текущий баланс кошелька.

## Запуск тестов

```bash
docker compose exec api pytest tests/ -v
```

## Стек

- Python 3.12
- FastAPI
- SQLAlchemy 2 (async)
- asyncpg
- PostgreSQL 16
- Alembic
- Docker Compose
