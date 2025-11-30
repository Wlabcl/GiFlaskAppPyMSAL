info_contractors_columns = [
    ("text", "menuCompanyName", "menuCompanyName", "", "_info_contractor", None),
    ("text", "shortCompanyName", "Skrót nazwy", "", "_info_contractor", None),
    ("text", "NIP", "NIP", "", "_info_contractor", None),
    ("text", "REGON", "REGON", "", "_info_contractor", None),
    ("text", "KRS", "KRS", "", "_info_contractor", None),
    ("choice", "contractorType", "Typ kontrahenta", "", "_info_contractor", 
     {"choices": ["Klient", "Dostawca", "Podwykonawca", "Inne"], "default": "Inne"}),
    ("multiline_text", "companyAddress", "Adres firmy", "", "_info_contractor", None),
    ("text", "companyCity", "Miasto", "", "_info_contractor", None),
    ("text", "postalCode", "Kod pocztowy", "", "_info_contractor", None),
    ("text", "companyCountry", "Kraj", "", "_info_contractor", None),
    ("text", "companyEmail", "Email", "", "_info_contractor", None),
    ("text", "companyPhone", "Telefon", "", "_info_contractor", None),
    # ("hyperlinkOrPicture", "companyUrll", "Strona WWW", "", "_info_contractor",
    #  {"isPicture": False}),
    ("boolean", "companyIsActive", "Aktywny kontrahent", "", "_info_contractor", None)
]

info_contractors_columns_data = [
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "menuCompanyName",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "ebcf54ea-6587-4501-9038-75e0de4d061d",
      "indexed": False,
      "name": "menuCompanyName",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Skr\u00f3t nazwy",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "027f80dc-d242-4f23-8aac-b07534127f59",
      "indexed": False,
      "name": "shortCompanyName",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "NIP",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "2721bbf1-bd16-42d6-956e-5174496bfdaa",
      "indexed": False,
      "name": "NIP",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "REGON",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "0d8cfd6b-8ea7-4c5d-ad2d-dd60842a2505",
      "indexed": False,
      "name": "REGON",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "KRS",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "9587dfae-d884-41e2-bf60-b44d0a765ad8",
      "indexed": False,
      "name": "KRS",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "choice": {
        "allowTextEntry": False,
        "choices": [
          "Klient",
          "Dostawca",
          "Podwykonawca",
          "Inne"
        ],
        "displayAs": "dropDownMenu"
      },
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Typ kontrahenta",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "41f8da2e-55ee-480d-bbe0-e94fc9a29b8f",
      "indexed": False,
      "name": "contractorType",
      "readOnly": False,
      "required": False
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Adres firmy",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "b390fc2f-5821-493f-befa-95f3e54d5874",
      "indexed": False,
      "name": "companyAddress",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": True,
        "appendChangesToExistingText": False,
        "linesForEditing": 6,
        "textType": "richText"
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Miasto",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "b879ae67-07b0-49a7-afea-aaf5e4924b79",
      "indexed": False,
      "name": "companyCity",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Kod pocztowy",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "6d4f3508-33c9-4398-800b-2758dfeb6a6e",
      "indexed": False,
      "name": "postalCode",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Kraj",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "b47237ed-d7d8-489d-817d-d8828afd95fd",
      "indexed": False,
      "name": "companyCountry",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Email",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "61b76b53-6136-4db9-a5ae-23bd544892f3",
      "indexed": False,
      "name": "companyEmail",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Telefon",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "580324d7-0c93-4c6f-9de8-b5f3973de459",
      "indexed": False,
      "name": "companyPhone",
      "readOnly": False,
      "required": False,
      "text": {
        "allowMultipleLines": False,
        "appendChangesToExistingText": False,
        "linesForEditing": 0,
        "maxLength": 255
      }
    },
    {
        "columnGroup": "_info_contractor",
        "description": "",
        "displayName": "companyUrl",
        "enforceUniqueValues": False,
        "hidden": False,
        "id": "5907b06b-043f-4d32-ac2d-e98d3bfaebe6",
        "indexed": False,
        "name": "companyUrl",
        "readOnly": False,
        "required": False
    },
    {
      "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2C63f51c69-cacf-4e02-95c1-f3def670b616%2Cd5cf2ba7-232f-4168-9de1-52c7690e381a')/columns/$entity",
      "boolean": {},
      "columnGroup": "_info_contractor",
      "description": "",
      "displayName": "Aktywny kontrahent",
      "enforceUniqueValues": False,
      "hidden": False,
      "id": "695c9239-80fc-4ad0-a83f-a7fa6109f870",
      "indexed": False,
      "name": "companyIsActive",
      "readOnly": False,
      "required": False
    }
  ]

