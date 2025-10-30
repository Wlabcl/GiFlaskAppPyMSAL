# 📘 Microsoft Graph — Типы полей и колонок SharePoint

> Справочник по `@odata.type` и схемам колонок Microsoft Graph API  
> (актуально для SharePoint Online, API `/sites/{id}/lists/{id}/columns` и `/items`)

---

## 🧩 1. Общая структура поля

Каждая колонка (column) или значение (fieldValue) имеет тип `@odata.type`, указывающий, какой тип данных хранится в SharePoint.

---

## 🛡️ 2. Список типов `@odata.type`

| Тип поля в SharePoint           | Тип Graph API (значение)                | Тип Graph API (определение)                 | Пример JSON                                                    |
|---------------------------------|-----------------------------------------|---------------------------------------------|----------------------------------------------------------------|
| **Single line of text**         | `microsoft.graph.fieldValueText`        | `microsoft.graph.textColumn`                | `"Title": "Иван Иванов"`                                       |
| **Multiple lines of text**      | `microsoft.graph.fieldValueText`        | `microsoft.graph.multilineTextColumn`       | `"Opis": "Длинный текст..."`                                   |
| **Number**                      | `microsoft.graph.fieldValueNumber`      | `microsoft.graph.numberColumn`              | `"Cena": 1500`                                                 |
| **Boolean (Yes/No)**            | `microsoft.graph.fieldValueBoolean`     | `microsoft.graph.booleanColumn`             | `"Aktywny": true`                                              |
| **Date and Time**               | `microsoft.graph.fieldValueDateTime`    | `microsoft.graph.dateTimeColumn`            | `"Data": "2025-10-15T00:00:00Z"`                               |
| **Choice (Dropdown)**           | `microsoft.graph.fieldValueChoice`      | `microsoft.graph.choiceColumn`              | `"Status": "Nowy"`                                             |
| **MultiChoice**                 | `microsoft.graph.fieldValueMultiChoice` | `microsoft.graph.multiChoiceColumn`         | `"Tagi": ["HR", "Finanse"]`                                    |
| **Lookup**                      | `microsoft.graph.fieldValueLookup`      | `microsoft.graph.lookupColumn`              | `"Department": {"lookupId": "12", "lookupValue": "Finance"}`   |
| **User (Person/Group)**         | `microsoft.graph.fieldValueUser`        | `microsoft.graph.personOrGroupColumn`       | `"Owner": {"email": "user@domain.com"}`                        |
| **Hyperlink or Picture**        | `microsoft.graph.fieldValueHyperlink`   | `microsoft.graph.hyperlinkOrPictureColumn`  | `"Documenty": {"Url": "https://...", "Description": "Ссылка"}` |
| **Currency**                    | `microsoft.graph.fieldValueCurrency`    | `microsoft.graph.currencyColumn`            | `"Kwota": 2500.00`                                             |
| **Calculated**                  | --------------------------------------- | `microsoft.graph.calculatedColumn`          | `"Total": "=Cena*Sztuk"`                                       |
| **Taxonomy (Managed Metadata)** | `microsoft.graph.fieldValueTaxonomy`    | `microsoft.graph.taxonomyColumn`            | `"Kategoria": {"termLabel": "IT", "termGuid": "xxxx..."}`      |
| **Location**                    | `microsoft.graph.fieldValueLocation`    | `microsoft.graph.locationColumn`            | `"Miejsce": {"displayName": "Warszawa"}`                       |
| **JSON (Custom)**               | `microsoft.graph.fieldValueJson`        | ------------------------------------------- | `"Meta": {"key": "value"}`                                     |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

## 🏠 3. Примеры создания колонок

### 🔹 Text Column
```json
{
  "@odata.type": "microsoft.graph.textColumn",
  "displayName": "Opis",
  "name": "Opis",
  "description": "Opis elementu",
  "maxLength": 255
}
```

### 🔹 Choice Column
```json
{
  "@odata.type": "microsoft.graph.choiceColumn",
  "displayName": "Status",
  "name": "Status",
  "description": "Status zadania",
  "choice": {
    "choices": ["Nowy", "W toku", "Zakończony"],
    "displayAs": "dropDownMenu",
    "allowTextEntry": false
  }
}
```

### 🔹 Lookup Column
```json
{
  "@odata.type": "microsoft.graph.lookupColumn",
  "displayName": "Dział",
  "name": "Department",
  "lookupListId": "09e0387d-f48f-47ed-ac90-861997427ed6",
  "lookupColumnName": "Title"
}
```

### 🔹 Person or Group
```json
{
  "@odata.type": "microsoft.graph.personOrGroupColumn",
  "displayName": "Odpowiedzialny",
  "name": "Responsible",
  "allowMultipleSelection": false
}
```

### 🔹 Hyperlink
```json
{
  "@odata.type": "microsoft.graph.hyperlinkOrPictureColumn",
  "displayName": "Documenty",
  "name": "Documenty",
  "description": "Link do dokumentu"
}
```

---

## 🧮 4. Примеры значений в элементах списка (List Item Values)

```json
{
  "fields": {
    "@odata.type": "microsoft.graph.fieldValueSet",
    "Title": "Jan Kowalski",
    "Status": {
      "@odata.type": "microsoft.graph.fieldValueChoice",
      "value": "Nowy"
    },
    "Aktywny": {
      "@odata.type": "microsoft.graph.fieldValueBoolean",
      "value": true
    },
    "Documenty": {
      "@odata.type": "microsoft.graph.fieldValueHyperlink",
      "value": {
        "Url": "https://sblgroup.sharepoint.com/docs/file.pdf",
        "Description": "Dokument"
      }
    }
  }
}
```

---

## 🚫 5. Что не поддерживается

| Операция | Поддержка |
|-----------|------------|
| `defaultValue` на уровне **site column** | ❌ нет |
| Указание `@odata.type` при создании `site column` | ⚠️ не требуется |
| Поля типа **Calculated** через Graph API | ⚠️ частично |
| **Managed Metadata (Term Store)** | ✅ но только через `/termStore` |

---

## 📎 Полезные ссылки

- [Microsoft Graph — List columns](https://learn.microsoft.com/en-us/graph/api/resources/column-definition?view=graph-rest-1.0)
- [Microsoft Graph — FieldValueSet](https://learn.microsoft.com/en-us/graph/api/resources/fieldvalueset?view=graph-rest-1.0)
- [Microsoft Graph — SharePoint sites API](https://learn.microsoft.com/en-us/graph/api/resources/sharepoint?view=graph-rest-1.0)
- [Term Store API](https://learn.microsoft.com/en-us/graph/api/resources/termstore-api-overview?view=graph-rest-1.0)

