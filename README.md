# Практическая работа №3 по дисциплине «Шаблоны интеграций» — отказоустойчивый сервис заявок

**Выполнил:** студент группы ИВТ-ЦТКС-203М Зиннатуллин Данил.

FastAPI-сервис проверяет наличие запчастей через внешний HTTP REST API и независимо
возвращает заявки из памяти. Python 3.12+, Uvicorn, HTTPX AsyncClient, Pydantic,
asyncio, logging, pytest и pytest-asyncio.

## Контракт склада

В исходном репозитории отсутствуют `warehouse.openapi.json`, презентация и предыдущие
практические работы. Реализован контракт, приведённый в тексте задания; он не выдаётся
за оригинальную OpenAPI-спецификацию:

```http
GET /v1/parts/P-42/availability?quantity=3
```

```json
{"sku": "P-42", "quantity": 3, "available": true}
```

400 означает некорректный запрос, 404 — неизвестный артикул, 503 — временную
недоступность. Проверяются JSON, типы полей и соответствие sku/quantity запросу.
Полноценный сервис склада не реализован: тесты используют HTTPX MockTransport.
Для ручной демонстрации доступна отдельная заглушка `app/demo_warehouse.py`.

## Архитектура

```mermaid
flowchart LR
    User[Пользователь] --> API[FastAPI]
    API --> Orders[WorkOrderService]
    Orders --> Memory[WorkOrderRepository: память]
    API --> Availability[AvailabilityService: общий бюджет]
    Availability --> Bulkhead[Bulkhead: 3 операции]
    Bulkhead --> Circuit[CircuitBreaker]
    Circuit --> Retry[Retry: до 2 попыток]
    Retry --> Timeout[Timeout: 1 секунда]
    Timeout --> Client[WarehouseClient: отдельный AsyncClient]
    Client --> Warehouse[Внешний склад]
```

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant A as AvailabilityService
    participant B as Bulkhead
    participant C as CircuitBreaker
    participant W as WarehouseClient
    U->>A: Проверить наличие, бюджет 3 секунды
    A->>B: Занять слот без очереди
    alt Нет свободного слота
        B-->>A: BULKHEAD_FULL
    else Слот получен
        A->>C: Получить разрешение
        alt OPEN или занятый HALF_OPEN
            C-->>A: CIRCUIT_OPEN
        else Вызов разрешён
            loop До двух попыток; одна в HALF_OPEN
                A->>C: Проверить поколение разрешения
                A->>W: GET с таймаутом 1 секунда
                W-->>A: Ответ или технический сбой
                Note over A: Перед повтором: async sleep 200–250 мс
            end
            A->>C: Учесть один окончательный результат
        end
        A->>B: Освободить слот в finally
    end
    A-->>U: Достоверное наличие или UNKNOWN с причиной
```

HTTP-клиент, Circuit Breaker и Bulkhead создаются один раз в lifespan каждого
экземпляра приложения. Клиент закрывается при остановке. Обработчик заявки
не использует эти объекты и не обращается к складу.

## Паттерны

- **Timeout**: `asyncio.timeout` охватывает ожидание HTTP, чтение и обработку ответа;
  дополнительно настроен HTTPX timeout. Попытка ограничена 1 секундой, вся проверка —
  3 секундами, включая повторы и задержки. При истечении бюджета локальное ожидание
  отменяется, ресурсы освобождаются.
- **Retry**: максимум две попытки; асинхронная задержка 0.2 секунды плюс jitter
  0–0.05 секунды. Повторяются 502/503/504, транспортные ошибки и таймауты.
  400/404, `available=false`, повреждённый ответ и локальные отказы не повторяются.
  GET только читает остатки, поэтому повтор не изменяет склад. Внешний timeout
  отменяет повтор или задержку при исчерпании бюджета.
- **Circuit Breaker**: три последовательных окончательных технических сбоя открывают
  выключатель на 10 секунд. Затем один запрос получает HALF_OPEN без Retry.
  Успех, включая контрактные 400/404, закрывает выключатель и сбрасывает ошибки;
  технический сбой повторно открывает его. Короткий asyncio.Lock защищает переходы,
  сетевой вызов выполняется вне блокировки. Поколение разрешения защищает от поздних
  ответов, а перед каждой попыткой проверяется его актуальность. Отмена пробного
  вызова возвращает выключатель в OPEN.
- **Bulkhead**: максимум три логические операции, включая задержки Retry. Использован
  эквивалент семафора — счётчик внутри одного event loop: проверка и увеличение не
  содержат await и выполняются атомарно относительно других задач. Очереди нет;
  лишний запрос сразу получает 503. Освобождение в finally работает при отмене.
  Отдельный HTTP-пул ограничен тем же числом соединений.
- **Fallback**: при техническом сбое `available=null`, `status=UNKNOWN` и причина;
  недоступность никогда не превращается в `available=false`.

## Структура

```text
app/
  __init__.py, __main__.py, main.py, config.py, models.py, exceptions.py, diagnostics.py
  api/parts.py, work_orders.py, health.py
  clients/warehouse_client.py
  repositories/work_order_repository.py
  services/availability_service.py, work_order_service.py
  patterns/timeout.py, retry.py, circuit_breaker.py, bulkhead.py
tests/
  test_availability.py, test_work_orders.py, test_warehouse_client.py
  test_timeout.py, test_retry.py, test_circuit_breaker.py, test_bulkhead.py
  test_health.py, test_integration.py
.env.example, .gitignore, pytest.ini, requirements.txt
Dockerfile, docker-compose.yml, .dockerignore
README.md, REPORT.txt
```

## Запуск из корня репозитория

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Укажите настоящий адрес склада в .env:
$env:WAREHOUSE_BASE_URL = "http://localhost:8081"
uvicorn app.main:app --reload
```

Swagger UI: http://localhost:8000/docs. OpenAPI: http://localhost:8000/openapi.json.
Для запуска с портом из `APP_PORT` используйте `python -m app`.
Команда `uvicorn` использует собственные параметры порта (`--port`), по умолчанию 8000.
Все параметры из `.env.example` читаются из окружения или `.env` и проверяются Pydantic
при запуске; окружение имеет приоритет. `.env` в Git не включается.

```powershell
pytest -v
# Равнозначный способ:
python -m pytest -v
```

Docker Compose:

```powershell
# localhost в контейнере — сам контейнер; склад на хосте доступен так:
$env:WAREHOUSE_BASE_URL = "http://host.docker.internal:8081"
docker compose config --quiet
docker compose up --build
```

Без `.env` Compose использует `host.docker.internal:8081`. Если `.env` скопирован
из примера, замените в нём адрес или задайте переменную окружения, как показано выше.

## Демонстрационный склад для скриншотов

Запуск приложения вместе с заглушкой:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

Swagger приложения: http://localhost:8000/docs. Swagger заглушки: http://localhost:8081/docs.
У заглушки фиксированный остаток `P-42`: 10 штук. Количество 3 возвращает
`AVAILABLE`, 11 — `NOT_AVAILABLE`, неизвестный артикул — HTTP 404.
Остаток не уменьшается: это демонстрация проверки, без резервирования.
Демонстрационная конфигурация направляет приложение к контейнеру `warehouse-demo`.

Для демонстрации отказа остановите склад:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml stop warehouse-demo
# Восстановление склада (после открытия Circuit Breaker подождите 10 секунд):
docker compose -f docker-compose.yml -f docker-compose.demo.yml start warehouse-demo
```

Остановка обоих сервисов:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml down
```

## API и отказы

```powershell
curl.exe "http://localhost:8000/api/v1/parts/P-42/availability?quantity=3"
curl.exe "http://localhost:8000/api/v1/work-orders/42"
curl.exe "http://localhost:8000/health/live"
curl.exe "http://localhost:8000/health/ready"
curl.exe "http://localhost:8000/health/diagnostics"
```

Артикул: 1–64 латинских буквы, цифры, дефис или подчёркивание. Количество — обязательное
положительное целое число. Ошибки валидации возвращают 400 вместо стандартного 422.

| Сценарий | HTTP | status / reason |
|---|---|---|
| Запчастей достаточно | 200 | AVAILABLE, available=true |
| Запчастей недостаточно | 200 | NOT_AVAILABLE, available=false |
| Неверные параметры / склад вернул 400 | 400 | detail / INVALID_REQUEST |
| Неизвестный артикул | 404 | UNKNOWN_SKU |
| Склад недоступен | 503 | WAREHOUSE_UNAVAILABLE |
| Выключатель открыт | 503 | CIRCUIT_OPEN |
| Слоты заняты | 503 | BULKHEAD_FULL |
| Время истекло | 504 | WAREHOUSE_TIMEOUT |
| Повреждённый ответ | 502 | INVALID_WAREHOUSE_RESPONSE |
| Заявка существует / отсутствует | 200 / 404 | Заявка / detail |

Технические отказы содержат `sku`, `quantity`, `available=null`, `status=UNKNOWN`,
`reason` и сообщение. Каждому HTTP-запросу назначается UUID в `X-Request-ID`;
он сохраняется в логах всех его попыток. Логи содержат события обращений, повторы,
переходы выключателя, занятость слотов, причину отказа и длительность запроса.
Readiness не зависит от склада; диагностика читает локальное состояние без HTTP-вызова.

## Проверки и ограничения

Фактически: **42 passed, 2 warnings** на Python 3.15.2 под Windows.
Два предупреждения исходят из зависимостей: устаревшие интеграции FastAPI/OpenTelemetry
и Starlette/HTTPX. Тесты не подавляют их. Проверены также запуск Uvicorn, получение
заявки, Swagger UI и OpenAPI (все HTTP 200). `docker compose config --quiet` проходит.
Сборка и запуск Docker не проверены: Docker Engine недоступен в текущем окружении.
Подробности проверки — в `REPORT.txt`.

Ключевой тест использует asyncio.Event: три HTTP-запроса удерживаются заглушкой,
четвёртый получает BULKHEAD_FULL, заявка возвращается быстрее 0.3 секунды, пока первые
три ещё ожидают; после освобождения заглушки все слоты свободны.

Состояние заявок и паттернов хранится в памяти и теряется при перезапуске.
Лимиты действуют на экземпляр приложения (при нескольких workers умножаются).
Открытый выключатель отклоняет запросы до следующей пробы даже после восстановления
склада. Retry увеличивает нагрузку. Отмена локального ожидания не отменяет работу
внешнего сервера. Bulkhead ограничивает внешние операции, но CPU и память остаются
общими. Проверка не резервирует запчасти. Интеграция с реальным складом не проверена.

В исходном Git нет коммитов main и удалённых веток; practice-3 создана как начальная
ветка. Поэтому сравнение `main..practice-3` пока недоступно. История не переписывалась,
отправка на сервер не выполнялась. После проверки можно отправить ветку:

```powershell
git push -u origin practice-3
```
