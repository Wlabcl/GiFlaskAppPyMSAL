content_type_hub_id = "sblgroupspzoo.sharepoint.com,63f51c69-cacf-4e02-95c1-f3def670b616,d5cf2ba7-232f-4168-9de1-52c7690e381a"

kontrahenci = [
  ("text", "fullCompanyName", "Nazwa firmy"),
  ("text", "shortCompanyName", "Skrót nazwy", "", "_counterparties_meta"),
  ("text", "NIP", "NIP", "", "_counterparties_meta"),
  ("text", "REGON", "REGON", "", "_counterparties_meta"),
  ("text", "KRS", "KRS", "", "_counterparties_meta"),
  ("Person", "AccountManager", "Opiekun firmy"),
  ("Choice", "ContractorType", "Typ kontrahenta"),  #  Dostawca / Klient / Podwykonawca / Inne
  ("multiline_text", "Address", "Adres", "", "_counterparties"),
  ("text", "City", "Miasto", "", "_counterparties_meta"),
  ("text", "PostalCode", "Kod pocztowy", "", "_counterparties_meta"),
  ("text", "Country", "Kraj", "", "_counterparties_meta"),
  ("text", "Email", "Email", "", "_counterparties_meta"),
  ("text", "Phone", "Telefon", "", "_counterparties_meta"),
  ("Url", "Website", "Strona WWW"),
  ("boolean", "IsActive", "Aktywny kontrahent", "", "_counterparties_meta"),
  ("dateTime", "CreatedDate", "Data dodania"),
  ("User", "CreatedBy", "Dodano przez")
]