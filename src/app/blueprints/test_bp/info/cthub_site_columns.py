info_contractors_columns = [
  ("text", "menuCompanyName", "menuCompanyName", "", "_info_contractor", None),
  ("text", "shortCompanyName", "Skrót nazwy", "", "_info_contractor", None),
  ("text", "NIP", "NIP", "", "_info_contractor", None),
  ("text", "REGON", "REGON", "", "_info_contractor", None),
  ("text", "KRS", "KRS", "", "_info_contractor", None),
  ("choice", "contractorType", "Typ kontrahenta", "", "_info_contractor", {"choices": ["Klient", "Dostawca", "Podwykonawca", "Inne"], "default": "Inne"}),
  ("multiline_text", "companyAddress", "Adres firmy", "", "_info_contractor", None),
  ("text", "companyCity", "Miasto", "", "_info_contractor", None),
  ("text", "postalCode", "Kod pocztowy", "", "_info_contractor", None),
  ("text", "companyCountry", "Kraj", "", "_info_contractor", None),
  ("text", "companyEmail", "Email", "", "_info_contractor", None),
  ("text", "companyPhone", "Telefon", "", "_info_contractor", None),
  ("Url", "companyUrl", "Strona WWW", "", "_info_contractor", None),
  ("boolean", "companyIsActive", "Aktywny kontrahent", "", "_info_contractor", None)
]