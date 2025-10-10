from .base_client import GraphBaseClient, log_methods
from datetime import datetime
import base64
import os
import requests


@log_methods
class TestClient(GraphBaseClient):
    def __init__(self, auth, base_url):
        super().__init__(auth, base_url)
        self._resource = None

    def resource(self):
        if not self._resource:
            raise ValueError("Resource not set. Use set_resource('users' | 'sites').")
        return self._resource

    def set_resource(self, resource_name: str):
        allowed = {"users", "sites"}
        if resource_name not in allowed:
            raise ValueError(f"Unknown resource: {resource_name}")
        self._resource = resource_name
        return self  # чтобы можно было чейнить


    def get_ForBuild_invoices(self, user_id: str, year: int = None, month: int = None):
        """
        Получить все PDF-вложения из писем @forbuild.eu.
        Можно указать конкретный год/месяц или оставить пустым для выборки за всё время.
        """
        forbidden_prefixes = ('transfer',)

        # ---- временной диапазон ----
        if year and month:
            start = datetime(year, month, 1).isoformat() + "Z"
            end = (
                datetime(year + 1, 1, 1).isoformat() + "Z"
                if month == 12
                else datetime(year, month + 1, 1).isoformat() + "Z"
            )
            filter_part = f"receivedDateTime ge {start} and receivedDateTime lt {end}"
        else:
            filter_part = None  # без фильтра по дате

        # ---- базовый URL ----
        self.set_resource("users")
        base_url = f"/{self.resource()}/{user_id}/messages?"
        if filter_part:
            base_url += f"$filter={filter_part}"
        base_url += (
            ("&" if filter_part else "")
            + "$select=id,sender,subject,receivedDateTime,hasAttachments"
            + "&$top=100"
        )

        all_messages = []
        next_url = base_url

        while next_url:
            resp = self.get(next_url)
            data = resp.json()
            all_messages.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith(self.base_url):
                next_url = next_url.replace(self.base_url, "")

        # фильтруем по домену и наличию вложений
        messages = [
            m for m in all_messages
            if m.get("hasAttachments")
            and m.get("sender", {}).get("emailAddress", {}).get("address", "").endswith("@forbuild.eu")
        ]

        result = []
        for msg in messages:
            msg_id = msg["id"]
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime", "")
            sender = msg.get("sender", {}).get("emailAddress", {}).get("address", "")

            attachments = self.get(f"/users/{user_id}/messages/{msg_id}/attachments").json().get("value", [])
            for a in attachments:
                if a["@odata.type"] != "#microsoft.graph.fileAttachment":
                    continue
                name = a["name"].lower()
                if not name.endswith(".pdf") or name.startswith(forbidden_prefixes):
                    continue

                result.append({
                    "message_id": msg_id,
                    "sender": sender,
                    "subject": subject,
                    "receivedDateTime": date,
                    "attachment_name": a["name"]
                })

        return result

