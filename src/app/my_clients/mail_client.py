from .base_client import GraphBaseClient, log_methods
from datetime import datetime
import base64
import os
import requests


@log_methods
class MailClient(GraphBaseClient):
    def resource(self):
        return "users"

  
    def __init__(self, auth, base_url):
        super().__init__(auth, base_url)
        self._resource = None

    def set_resource(self, name: str):
        allowed = {"users", "sites"}
        if name not in allowed:
            raise ValueError(f"Unknown resource: {name}")
        self._resource = name
        return self

    def resource(self):
        if not self._resource:
            raise ValueError("Resource not set. Use set_resource('sites').")
        return self._resource

# --------------------------------
# Mail
    def get_allegro_orders_messages(
        self,
        user_id: str,
        year: int = None,
        month: int = None,
        sender: str = None
    ) -> list[Message]:
        """Выборка писем с вложениями и телом сообщения."""

        base_filter = [""]

        if year and month:
            start = datetime(year, month, 1).isoformat() + "Z"
            end = datetime(year + (month == 12), (month % 12) + 1, 1).isoformat() + "Z"
            base_filter.append(f"receivedDateTime ge {start} and receivedDateTime lt {end}")

        if sender:
            base_filter.append(f"sender/emailAddress/address eq '{sender}'")

        filter_query = " and ".join(base_filter)
        url = (
            f"/users/{user_id}/messages?"
            f"$filter={filter_query}"
            f"&$select=id,subject,receivedDateTime,sender,hasAttachments"
            # TODO: фильм по subject 
            # TODO: фильтр по ярлыку
            f"&$top=70"
        )

        messages_list = []
        for msg in self._paginate(url):
            msg_id = msg.get("id")
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime")
            sender_addr = self._safe_get(msg, "sender", "emailAddress", "address", default="")

            message = Message(
                client=self,
                user_id=user_id,
                message_id=msg_id,
                subject=subject,
                sender=sender_addr,
                receivedDateTime=date,
                attachments=attachments_list,
            )
            message.body = MessageBody(self, user_id, msg_id)
            messages_list.append(message)

        return messages_list