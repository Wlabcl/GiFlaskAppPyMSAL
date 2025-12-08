**Архитектура каталогов с Flask Blueprints**
Ниже приведена оптимальная архитектура каталогов для Flask-проекта с Blueprints, учитывающая:
- Blueprints как слои UI/API,
- Domain Layer (entities, services),
- Infrastructure Layer (БД, репозитории, мапперы),
- Application Layer (оркестрация, фасады),
- Парсеры (Allegro) как доменные сервисы,
- Отчёты и агрегации,
- Лёгкую интеграцию SQLAlchemy.
- Структура полностью масштабируема и не смешивает слои.

src/
  app/
    __init__.py
    extensions.py            # SQLAlchemy, Migrate, Celery, Redis, etc.

    blueprints/
      __init__.py
      api/                   # API endpoints → представление
        __init__.py
        orders_bp/
          __init__.py
          routes.py
          schemas.py         # pydantic / marshmallow (если нужно)
        reports_bp/
          __init__.py
          routes.py
        test_bp/
          __init__.py
          routes.py
      ui/                    # HTML-страницы, если нужны
        __init__.py
        dashboard_bp/
          __init__.py
          routes.py
          templates/
          static/

    application/             # фасады, orchestration
      __init__.py
      allegro_service.py     # единая точка запуска пайплайна
      report_service.py      # формирование отчётов

    domain/
      __init__.py

      entities/
        message.py
        purchase.py
        order.py
        seller.py
        delivery.py
        order_item.py

      services/
        parser/
          __init__.py
          html_cleaner.py
          text_splitter.py
          payment_parser.py
          offers_parser.py
          seller_parser.py
          delivery_parser.py
          recipient_parser.py
          allegro_parser.py

        report/
          __init__.py
          report_builder.py
          aggregators.py

        rules/               # Если решишь добавлять доменную логику/валидации
          purchase_rules.py
          order_rules.py

    infrastructure/
      __init__.py

      database/
        models/              # SQLAlchemy ORM модели
          __init__.py
          message_model.py
          purchase_model.py
          order_model.py
          seller_model.py
          delivery_model.py
          item_model.py

        mappers/             # Entity ↔ ORM
          __init__.py
          purchase_mapper.py
          order_mapper.py
          item_mapper.py
          seller_mapper.py
          delivery_mapper.py

        repositories/
          __init__.py
          purchase_repository.py
          order_repository.py
          seller_repository.py
          delivery_repository.py

      clients/               # внешние API / SMTP / Azure / Allegro REST
        __init__.py
        outlook_client.py
        allegro_rest_client.py

    utils/
      __init__.py
      logger.py
      helpers.py
      validators.py

  config.py
  wsgi.py
  manage.py                 # flask db migrate, run, etc.

**Краткое объяснение структуры**
1. blueprints/
UI слой: только маршруты + сериализация.
Вызовы идут в application/.
Никакой бизнес-логики здесь нет.

2. application/
Слой orchestration.
Пример: allegro_service.py
- принимает письма → вызывает доменные парсеры → собирает PurchaseEntity
- вызывает ReportBuilder
- отдает данные в UI или сохраняет в БД
Этот слой — фасад:
UI вызывает только его, а он управляет доменом.

3. domain/
Весь бизнес.
- entities — чистые классы, no Flask, no DB
- services/parser — парсеры Allegro
- services/report — отчетность, агрегаторы
- rules — доменная валидация (по желанию)
Домен ничего не знает о БД и Flask.

4. infrastructure/
Здесь весь SQLAlchemy.
- models — ORM
- mappers — Entity ↔ ORM
- repositories — CRUD-логика
- clients — внешние API
Также домен не знает об инфраструктуре.

5. utils/
Общие функции, логирование, хелперы.

**Пример потока данных**
1. blueprints/orders_bp/routes.py
получает HTTP-запрос → вызывает: order = allegro_service.process_message(message_id)

2. application/allegro_service.py
делает:
- достает HTML письма,
- вызывает HtmlCleaner → Parsers,
- строит PurchaseEntity,
- передает в ReportBuilder,
- сохраняет в репозиторий (при необходимости).

3. domain/services/parser/*
парсят HTML → создают domain entities.

4. infrastructure/repositories/*
сохраняют Entity в БД SQLAlchemy.