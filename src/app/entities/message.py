from dataclasses import dataclass, field
from typing import Optional, List, Dict


@dataclass
class MessageBodyEntity:
    client: object
    user_id: str
    message_id: str
    contentType: Optional[str] = field(default=None)
    _content: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def content(self) -> Optional[str]:
        """Ленивая загрузка содержимого письма."""
        if self._content is None:
            url = f"/users/{self.user_id}/messages/{self.message_id}?$select=body"
            data = self.client.get(url).json().get("body", {})
            self.contentType = data.get("contentType")
            self._content = data.get("content")
        return self._content

    def to_dict(self) -> Dict[str, str]:
        return {
            "body_contentType": self.contentType,
            "body_content": self.content
        }

@dataclass
class MessageAttachmentEntity:
    client: object
    user_id: str
    message_id: str
    attachment_id: str
    name: str
    contentType: str
    size: int
    _contentBytes: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def contentBytes(self) -> Optional[str]:
        """Ленивая загрузка контента вложения."""
        if self._contentBytes is None:
            url = f"/users/{self.user_id}/messages/{self.message_id}/attachments/{self.attachment_id}"
            self._contentBytes = self.client.get(url).json().get("contentBytes")
        return self._contentBytes

    def to_dict(self) -> Dict:
        return {
            "attachment_name": self.name,
            "contentType": self.contentType,
            "size": self.size,
            "contentBytes": self.contentBytes
        }

@dataclass
class MessageEntity:
    client: object
    user_id: str
    message_id: str
    subject: str
    sender: str
    receivedDateTime: str
    attachments: List[MessageAttachmentEntity] = field(default_factory=list)
    body: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def get_body(self) -> str:
        if self.body is None:
            self.body = MessageBodyEntity(client=self.client, user_id=self.user_id, message_id=self.message_id)
        return self.body

    @property
    def get_attr(self):
        pass

    def to_dict(self) -> List[Dict[str, str | List[str]]]:
        """Сообщение с телом и вложениями."""
        rows = []
        body_data = self.get_body.to_dict()
        if not self.attachments:
            rows.append({
                "message_id": self.message_id,
                "subject": self.subject,
                "sender": self.sender,
                "receivedDateTime": self.receivedDateTime,
                **body_data,
                "attachment_name": None,
                "contentType": None,
                "size": None,
                "contentBytes": None,
            })
        else:
            for att in self.attachments:
                rows.append({
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **body_data,
                    **att.to_dict(),
                })
        return rows

    def to_dict_without_body(self) -> List[Dict[str, str | List[str]]]:
        """Сообщение без тела (только метаданные и вложения)."""
        rows = []
        if not self.attachments:
            rows.append({
                "message_id": self.message_id,
                "subject": self.subject,
                "sender": self.sender,
                "receivedDateTime": self.receivedDateTime,
                "attachment_name": None,
                "contentType": None,
                "size": None,
                "contentBytes": None,
            })
        else:
            for att in self.attachments:
                rows.append({
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **att.to_dict(),
                })
        return rows

# def messages_to_dataframe(messages: List[Message], with_body: bool = True) -> pd.DataFrame:
#     rows = []
#     for msg in messages:
#         rows.extend(msg.to_dict() if with_body else msg.to_dict_without_body())
#     return pd.DataFrame(rows)
