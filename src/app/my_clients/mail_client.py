from .base_client import GraphBaseClient, log_methods
from datetime import datetime
import base64
import os
import requests


@log_methods
class MailClient(GraphBaseClient):
    def resource(self):
        return "users"

    def list_messages(self, user_id: str, top: int = 10):
        endpoint = f"/{self.resource()}/{user_id}/messages?$top={top}"
        return self.get(endpoint).json()

    def get_message(self, user_id: str, message_id: str):
        endpoint = f"/{self.resource()}/{user_id}/messages/{message_id}"
        return self.get(endpoint).json()

    def send_message(self, user_id: str, subject: str, body: str, to_recipients: list):
        endpoint = f"/{self.resource()}/{user_id}/sendMail"
        payload = {
            "message": {
                "subject": subject,
                "body": {"contentType": "Text", "content": body},
                "toRecipients": [{"emailAddress": {"address": addr}} for addr in to_recipients],
            }
        }
        return self.post(endpoint, json=payload)

    def list_folders(self, user_id: str):
        endpoint = f"/{self.resource()}/{user_id}/mailFolders"
        return self.get(endpoint).json()

    def get_month_messages(self, user_id: str, year: int, month: int):
        start = datetime(year, month, 1).isoformat() + "Z"
        end = (
            datetime(year + 1, 1, 1).isoformat() + "Z"
            if month == 12
            else datetime(year, month + 1, 1).isoformat() + "Z"
        )
        query = (
            f"/{self.resource()}/{user_id}/messages?"
            f"$filter=receivedDateTime ge {start} and receivedDateTime lt {end}"
            f"&$select=id,subject,receivedDateTime,hasAttachments"
            f"&$top=100"
        )
        data = self.get(query).json().get("value", [])
        return [m for m in data if m.get("hasAttachments")]

    def get_pdf_attachments(self, user_id: str, message_id: str, save_dir="pdfs"):
        os.makedirs(save_dir, exist_ok=True)
        attachments = self.get(
            f"/users/{user_id}/messages/{message_id}/attachments"
        ).json().get("value", [])
        pdf_files = []
        for a in attachments:
            if a["@odata.type"] == "#microsoft.graph.fileAttachment" and a["name"].lower().endswith(".pdf"):
                path = os.path.join(save_dir, a["name"])
                with open(path, "wb") as f:
                    f.write(base64.b64decode(a["contentBytes"]))
                pdf_files.append(path)
        return pdf_files

    def upload_to_sharepoint(self, site_id: str, drive_id: str, file_path: str, auth):
        filename = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            content = f.read()
        endpoint = f"/sites/{site_id}/drives/{drive_id}/root:/{filename}:/content"
        headers = {"Authorization": f"Bearer {auth.get_token()}"}
        resp = requests.put(f"https://graph.microsoft.com/v1.0{endpoint}", headers=headers, data=content)
        resp.raise_for_status()
        return resp.json()

    def process_month_pdfs(self, auth, user_id, site_id, drive_id, year, month):
        messages = self.get_month_messages(user_id, year, month)
        for msg in messages:
            pdfs = self.get_pdf_attachments(user_id, msg["id"])
            for pdf in pdfs:
                self.upload_to_sharepoint(site_id, drive_id, pdf, auth)

# TODO: перезапись файлов
    def get_filtered_month_pdfs(self, user_id: str, year: int, month: int):
        """
        Возвращает все PDF-вложения за месяц, исключая файлы с запрещёнными префиксами.
        Обрабатывает все страницы результатов.
        """
        forbidden_prefixes = (
            '[', 'transfer', 'proforma', 'formularz',
            'regulamin', 'warunki', 'informacje', 'upowa',
            'polityka'
        )

        start = datetime(year, month, 1).isoformat() + "Z"
        end = (
            datetime(year + 1, 1, 1).isoformat() + "Z"
            if month == 12
            else datetime(year, month + 1, 1).isoformat() + "Z"
        )

        # TODO: получить только полученные письма для пользователя
        base_url = (
            f"/{self.resource()}/{user_id}/messages?"
            f"$filter=receivedDateTime ge {start} and receivedDateTime lt {end}"
            f"&$select=id,sender,subject,receivedDateTime,hasAttachments"
            f"&$top=100"
        )

        all_messages = []
        next_url = base_url

        # --- постраничная загрузка писем ---
        while next_url:
            resp = self.get(next_url)
            data = resp.json()
            all_messages.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith("https://graph.microsoft.com/v1.0"):
                next_url = next_url.replace("https://graph.microsoft.com/v1.0", "")

        messages = [m for m in all_messages if m.get("hasAttachments")]
        result = []

        # --- сбор вложений ---
        for msg in messages:
            msg_id = msg["id"]
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime", "")
            sender = msg.get("sender", {}).get("emailAddress").get("address")

            attachments_resp = self.get(f"/users/{user_id}/messages/{msg_id}/attachments").json()
            for a in attachments_resp.get("value", []):
                if a["@odata.type"] != "#microsoft.graph.fileAttachment":
                    continue
                name = a["name"].lower()
                if not name.endswith(".pdf"):
                    continue
                if name.startswith(forbidden_prefixes):
                    continue

                result.append({
                    "message_id": msg_id,
                    "sender": sender, 
                    "subject": subject,
                    "receivedDateTime": date,
                    "attachment_name": a["name"]
                })

        return result

    def get_AllegroPayBusiness_orders():
        # TODO: subject.endswifich("z Allegro Pay Business")
        # TODO: body: забрать Numer płatności - '2c9c4a62-9f9c-11f0-a417-fd831f6ae8ec'
        # TODO: subject.startwich("Twoja faktura za zakup")
        # TODO: body: забрать Numer płatności - '2c9c4a62-9f9c-11f0-a417-fd831f6ae8ec'
        # TODO: скачать вложения
        pass
    
    def get_ForBuild_invoices(
            self, user_id: str,
            sender_domain: str = None,
            year: int = None, month: int = None,
            excluded_file_prefixes: tuple = None,
            file_extension: str = None
        ):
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

