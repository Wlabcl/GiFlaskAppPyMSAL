# GiFlaskAppPyMSAL

# SBL HR
info.hr@sblgroup.pl
info.hr@SBLGroupSpzoo.onmicrosoft.com
"data": {
    "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites/$entity",
    "createdDateTime": "2025-10-30T07:41:06.737Z",
    "description": "",
    "displayName": "SBL HR",
    "id": "sblgroupspzoo.sharepoint.com,abe86290-c4c0-4256-a3c9-022069d79349,fc03425a-0285-44fa-a905-13f634ce9a90",
    "lastModifiedDateTime": "2025-11-01T00:25:27Z",
    "name": "sbl_hr",
    "root": {},
    "siteCollection": {
      "hostname": "sblgroupspzoo.sharepoint.com"
    },
    "webUrl": "https://sblgroupspzoo.sharepoint.com/sites/sbl_hr"
  }

# List: Ewidencja Czasu Pracy (один список Ewidencja Czasu Pracy для всех проектов; ежедневные записи — одна запись = один работник + один день.)

| DisplayName  | InternalName     | Тип                           | Примечание                                     |
| ------------ | ---------------- | ----------------------------- | ---------------------------------------------- |
| Проект       | Project          | Lookup (список Projects)      | ссылка на объект/инвестицию                    |
| Месяц        | Month            | Text (формат YYYY-MM)         | для быстрых сводок и фильтров                  |
| Дата         | WorkDate         | Date (dateOnly)               | день записи (ключевой фильтр)                  |
| Сотрудник    | Worker           | Lookup (список Pracownicy EW) | кто работал                                    |
| Тип часа     | HourType         | Choice (np. W, U, O, 2, ...)  | тип дня/смены                                  |
| Часы         | Hours            | Number                        | количество часов за день                       |
| Ставка       | HourlyRate       | Number (decimal)              | ставка на момент записи (копия из прайс-листа) |
| Kwota netto  | NetAmount        | Currency/Number               | вычисляется/записывается (Hours * HourlyRate)  |
| VAT%         | VatRate          | Number                        | ставка НДС                                     |
| Kwota brutto | GrossAmount      | Currency/Number               | Net*(1+VAT/100) или рассчитывает Flow          |
| Источник     | SourceFile       | Text                          | имя / id PDF-прикрепления (опционально)        |
| Notes        | Notes            | Multiple lines of text        | комментарии                                    |
|              | WorkTypeCategory | (projektowa/kontakt)          |                                                |
|              | TimesheetId      | (если нужен групповой id)     |                                                |


# Индексирование (Цель: оставаться в пределах List View Threshold (5000) и быстро выполнять фильтры.)

Основные правила:
1. Индексируй поля, по которым будешь фильтровать в первых условиях. SharePoint использует индекс для первого фильтра во view.
    Примеры: Project, WorkDate, Worker, Month.
2. Создавай одиночные индексы (single-column) для этих полей.
    Обычно достаточно: WorkDate, Project, Worker, Month.
3. Для часто встречающихся составных фильтров делай composite index (двухполосный).
    Пример: если часто запрашиваешь Project AND WorkDate, создай composite (Project, WorkDate).
4. Формируй представления (views), которые сначала фильтруют по индексированному полю, чтобы результат выборки был <5000 элементов.
    Пример: view «Текущий месяц по проекту» → фильтр Project eq X AND WorkDate >= 2025-10-01 и WorkDate <= 2025-10-31. Если Project индексирован, то запрос быстрый.
5. Не индексируй поля с очень высокой кардинальностью, если они не используются в фильтрах (например длинный текст). Индекс для них малоэффективен.
6. Максимумы и лимиты:
    - В SharePoint Online можно создавать до 20 индексов на список (single + composite включительно). (Практически этот лимит достаточен.)
    - Composite index повышает гибкость фильтров, но не заменяет правильный дизайн фильтра (всегда ставь наиболее селективный индекс первым).
7. Индексация даты:
    - Для дат лучше иметь поле WorkDate (dateOnly).
    - Также удобно иметь поле Month (текст YYYY-MM) и индексировать его. Тогда выборки Month = '2025-10' крайне быстрые.
8. Архивация старых данных:
    - Для исторических записей (>12–24 мес) можно переносить в архивный список/библиотеку (CSV/Excel). Это снижает рабочую нагрузку и помогает держать «active» список компактным.



# ROADMAP
1. Создать новый список CzasPracy с полями из раздела 1.
2. Настроить индексы (Project, WorkDate, Worker, Month).
3. Написать миграционный скрипт, который преобразует существующие строки 01–31 в ежедневные записи. Тестировать на копии списка.
4. Настроить Power Automate flow:
    - при создании/изменении записи копировать HourlyRate из Pracownicy EW в поле HourlyRate;
    - вычислять NetAmount и GrossAmount и записывать в строку.
5. Создать стандартные представления и права доступа.
6. Архивировать старые данные по политике (например, перенос в архивный список ежегодно).

🔹 создание всех Site Columns →
🔹 создание ContentType →
🔹 создание списка →
🔹 прикрепление ContentType →
🔹 добавление тестовых записей

# Практическa (Пример)
-Создай single-column индексы: Project, WorkDate, Worker, Month.
-Если часто используешь фильтр Project + Month, добавь composite (Project, Month).
-Для отчётов Power BI используй прямой коннектор к этому списку; делай в модели индексы и агрегации на стороне BI.
-При создании View для пользователей: всегда включай фильтр по Month или Project (индексированным полям) в начале.


| Project              | Month   | WorkDate   | Worker                      | HourType | Hours | HourlyRate | NetAmount | VatRate | GrossAmount | Notes                      | WorkTypeCategory | TimesheetId         |
| -------------------- | ------- | ---------- | --------------------------- | -------- | ----- | ---------- | --------- | ------- | ----------- | -------------------------- | ---------------- | ------------------- |
| ADAMIETZ Brzozy/Maya | 2025-10 | 2025-10-01 | Jan Kowalski (pracownik)    | W        | 8.0   | 45.00      | 360.00    | 23      | 442.80      | Prace zbrojeniowe sekcja A | Praca fizyczna   | TS-2025-10-ADAMIETZ |
| ADAMIETZ Brzozy/Maya | 2025-10 | 2025-10-01 | Piotr Nowak (pracownik)     | W        | 10.0  | 42.00      | 420.00    | 23      | 516.60      | Nadgodziny w betoniarni    | Praca fizyczna   | TS-2025-10-ADAMIETZ |
| ADAMIETZ Brzozy/Maya | 2025-10 | 2025-10-02 | Jan Kowalski (pracownik)    | U        | 0.0   | 45.00      | 0.00      | 0       | 0.00        | Urlop wypoczynkowy         | Urlop            | TS-2025-10-ADAMIETZ |
| ADAMIETZ Brzozy/Maya | 2025-10 | 2025-10-03 | Piotr Nowak (pracownik)     | W        | 8.0   | 42.00      | 336.00    | 23      | 413.28      | Montaż zbrojenia B-1       | Projektowa       | TS-2025-10-ADAMIETZ |
| MAYA-II Warszawa     | 2025-10 | 2025-10-01 | Adam Wiśniewski (pracownik) | W        | 8.0   | 48.00      | 384.00    | 23      | 472.32      | Betonowanie płyty głównej  | Praca fizyczna   | TS-2025-10-MAYA     |
| MAYA-II Warszawa     | 2025-10 | 2025-10-02 | Adam Wiśniewski (pracownik) | O        | 8.0   | 48.00      | 384.00    | 23      | 472.32      | Praca w sobotę             | Projektowa       | TS-2025-10-MAYA     |

| Область                 | Решение                                                                         | Почему эффективно                                            |
| ----------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| **Хранение**            | 1 строка = 1 день работы одного человека                                        | Легко фильтровать, строить отчёты, считать по дате и объекту |
| **Индексация**          | Индексы на `Project`, `WorkDate`, `Worker`, `Month`                             | Быстрые фильтры и группировка даже при 100k+ строк           |
| **Дата/месяц**          | Поле `Month` в формате `YYYY-MM`                                                | Ускоряет выборки и группировку по месяцам                    |
| **Расчёт**              | `NetAmount = Hours * HourlyRate`, `GrossAmount = NetAmount * (1 + VatRate/100)` | Может считаться в Power Automate или вычисляемом поле        |
| **Ставка**              | Скопирована из связанного списка работников на момент записи                    | Исторически корректно (ставка не меняется задним числом)     |
| **Источник данных**     | Поле `SourceFile` хранит имя PDF/почты                                          | Можно проследить, из какого документа пришла запись          |
| **Тип дня**             | Короткие коды (`W`, `U`, `O`, `2`)                                              | Унифицированный выбор, удобно для отчётов                    |
| **Разделение проектов** | Поле `Project` — Lookup                                                         | Можно фильтровать по объекту и делать отчёты по каждому      |
| **Аналитика**           | Простые SUMIFS / GROUP BY в Power BI                                            | Эффективно работает на большом объёме данных                 |

| Поле              | Тип индекса | Комментарий                                |
| ----------------- | ----------- | ------------------------------------------ |
| `Project`         | single      | фильтры и группировки по объекту           |
| `WorkDate`        | single      | выборки по дате, недели, месяцу            |
| `Month`           | single      | месячные отчёты                            |
| `Worker`          | single      | сводки по сотруднику                       |
| `Project + Month` | composite   | оптимально для отчётов по объекту и месяцу |

| Поле                              | Формула / действие                                               |
| --------------------------------- | ---------------------------------------------------------------- |
| **Month**                         | `=TEXT([WorkDate],"yyyy-mm")`                                    |
| **NetAmount**                     | `=[Hours]*[HourlyRate]`                                          |
| **GrossAmount**                   | `=[NetAmount]*(1+[VatRate]/100)`                                 |
| **PaymentDueDate** *(если нужно)* | `=[WorkDate]+15`                                                 |
| **PaymentStatus**                 | выбор: `"Oczekuje"`, `"W trakcie"`, `"Zapłacono"`, `"Opóźnione"` |

# Архитектура учёта рабочего времени

| Поле             | Пример              | Примечание                                    |
| ---------------- | ------------------- | --------------------------------------------- |
| Project          | ADAMIETZ Brzozy     | ссылка на объект                              |
| Month            | 2025-10             | служебное поле (для группировки / фильтрации) |
| WorkDate         | 2025-10-29          | дата                                          |
| Worker           | Jan Kowalski        | lookup на список Pracownicy                   |
| HourType         | W                   | wybór: W, U, S, O, itp.                       |
| Hours            | 8                   | количество часов                              |
| HourlyRate       | 28.50               | из профиля сотрудника                         |
| NetAmount        | 228.00              | Hours × HourlyRate                            |
| VatRate          | 23%                 | если применяется                              |
| GrossAmount      | 280.44              | NetAmount × 1.23                              |
| Notes            | prace zbrojarskie   | описание                                      |
| WorkTypeCategory | Praca fizyczna      | выбор                                         |
| TimesheetId      | TS-2025-10-ADAMIETZ | группировка                                   |

| Категория         | Список                    | Кол-во строк | Связь           |
| ----------------- | ------------------------- | ------------ | --------------- |
| Основной          | **Ewidencja Czasu Pracy** | ~80 000/год  | содержит записи |
| Каталог           | **Pracownicy EW**         | 100–200      | lookup          |
| Каталог           | **Inwestycje**            | 5–10/год     | lookup          |
| Справочник        | **Typy godzin**           | 4–10         | lookup          |
| Справочник (опц.) | **WorkTypeCategories**    | 5–8          | lookup          |
| Служебный (опц.)  | **TimesheetSets**         | 10–20/год    | lookup          |

| Название списка                 | Назначение                | Основные поля                                               |
| ------------------------------- | ------------------------- | ----------------------------------------------------------- |
| **Pracownicy EW**               | Каталог сотрудников       | Imię, Nazwisko, PESEL, StawkaNaGodzinę, Telefon, Zawód      |
| **Inwestycje (Projects)**       | Объекты строительства     | Nazwa, Adres, Kierownik, Data rozpoczęcia, Data zakończenia |
| **Typy godzin (HourTypes)**     | Категории часов           | Kod (W/U/S/O), Opis                                         |
| **WorkTypeCategories** *(опц.)* | Категории вида работы     | Nazwa, Kolor, CzyProduktywna                                |
| **TimesheetSets** *(опц.)*      | Группы табелей / выгрузок | TimesheetId, Project, Month, Status, DataZamknięcia, Uwagi  |

# Content Type
# 1. CT_EwidencjaCzasuPracy (List: Ewidencja Czasu Pracy)
| Группа     | Поле             | Тип                        | Примечание                         |
| ---------- | ---------------- | -------------------------- | ---------------------------------- |
| Podstawowe | Project          | Lookup(Inwestycje)         | Объект строительства               |
| Podstawowe | Month            | Text                       | YYYY-MM                            |
| Podstawowe | WorkDate         | Date                       | дата работы                        |
| Pracownik  | Worker           | Lookup(Pracownicy EW)      | сотрудник                          |
| Pracownik  | HourType         | Lookup(Typy godzin)        | W, U, S, O                         |
| Dane       | Hours            | Number                     | количество часов                   |
| Dane       | HourlyRate       | Currency                   | ставка                             |
| Dane       | NetAmount        | Calculated                 | `=[Hours]*[HourlyRate]`            |
| Dane       | VatRate          | Choice                     | 0%, 8%, 23%                        |
| Dane       | GrossAmount      | Calculated                 | `=[NetAmount]*(1+([VatRate]/100))` |
| Dodatkowe  | Notes            | Multiple Lines             | описание                           |
| Dodatkowe  | WorkTypeCategory | Lookup(WorkTypeCategories) | категория                          |
| Dodatkowe  | TimesheetId      | Lookup(TimesheetSets)      | идентификатор табеля               |

# 2. CT_PracownikEW (List: Pracownicy EW)
| Поле            | Тип      | Примечание           |
| --------------- | -------- | -------------------- |
| Imię            | Text     |                      |
| Nazwisko        | Text     |                      |
| Telefon         | Text     |                      |
| Zawód           | Choice   |                      |
| StawkaNaGodzinę | Currency |                      |
| Urodziny        | Date     |                      |
| Status          | Choice   | aktywny / nieaktywny |
| NIP/PESEL       | Text     |                      |

# 3. CT_Inwestycja (List: Inwestycje)
| Поле             | Тип    | Примечание           |
| ---------------- | ------ | -------------------- |
| Nazwa            | Text   |                      |
| Adres            | Text   |                      |
| Kierownik        | Person |                      |
| Data rozpoczęcia | Date   |                      |
| Data zakończenia | Date   |                      |
| Status           | Choice | aktywna / zakończona |

# 4. CT_TypGodzin (List: Typy godzin)
| Поле  | Тип  | Примечание                                  |
| ----- | ---- | ------------------------------------------- |
| Kod   | Text | W, U, S, O                                  |
| Opis  | Text | W – praca, U – urlop, S – choroba, O – inne |
| Kolor | Text | можно использовать в PowerApps              |

# 5. CT_WorkTypeCategory (List: )
| Поле           | Тип    | Примечание                            |
| -------------- | ------ | ------------------------------------- |
| Nazwa          | Text   | np. "Montaż", "Zbrojenie", "Projekt"  |
| CzyProduktywna | Yes/No | для отчётов                           |
| Kolor          | Text   | для визуализаций Power BI / PowerApps |

# 6. CT_TimesheetSet (List: )
| Поле           | Тип                | Примечание                    |
| -------------- | ------------------ | ----------------------------- |
| TimesheetId    | Text               | уникальный ID (TS-2025-10-01) |
| Project        | Lookup(Inwestycje) |                               |
| Month          | Text               |                               |
| Status         | Choice             | Draft / Closed / Exported     |
| DataZamknięcia | Date               |                               |
| Uwagi          | Multiple Lines     |                               |

# Content Type Parent
| Parent | Content Type           |
| ------ | ---------------------- |
| Item   | CT_PracownikEW         |
| Item   | CT_Inwestycja          |
| Item   | CT_TypGodzin           |
| Item   | CT_WorkTypeCategory    |
| Item   | CT_TimesheetSet        |
| Item   | CT_EwidencjaCzasuPracy |


# Альтернатива по структуре хранения

📦 Этот список — основной, “журнал записей”.
В нём будет много строк (в твоём случае: 60 работников × 20 дней × 6 объектов × 12 мес ≈ 86 000 строк/год).
SharePoint спокойно выдерживает до 300 000–400 000 строк, если всё оптимизировано.

| Вариант                              | Когда подходит                      | Плюсы                                                 | Минусы                                 |
| ------------------------------------ | ----------------------------------- | ----------------------------------------------------- | -------------------------------------- |
| **1. Всё в одном списке**            | До 100 000 строк, 5–6 объектов      | просто, одна логика                                   | со временем становится медленно        |
| **2. 1 список = 1 объект (Project)** | 5–10 активных объектов, много людей | быстро работает, можно делегировать права по объектам | сложнее отчёты “по всем объектам”      |
| **3. 1 список = 1 месяц**            | огромные объёмы (>200k строк/год)   | легко архивировать, быстро фильтровать                | неудобно при кросс-проектной аналитике |
