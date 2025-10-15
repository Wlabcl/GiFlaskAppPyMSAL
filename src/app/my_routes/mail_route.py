import json
from flask import Blueprint, jsonify, request
from app.my_routes.base_route import BaseRoute


bp = Blueprint("mail", __name__)

class MailRoute(BaseRoute):
    
    # def __init__(self, client_name):
    #     super().__init__(client_name)

    pass


@bp.route("/mail/<client_name>/<user_id>/<int:year>/<int:month>", methods=["GET"])
def process_month_pdfs(client_name, user_id, year, month):
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404

    try:
        site_id = request.args.get("site_id")
        drive_id = request.args.get("drive_id")
        auth = clients[client_name]["mail"].auth

        result = clients[client_name]["mail"].process_month_pdfs(
            auth, user_id, site_id, drive_id, year, month
        )

        return jsonify({"status": "success", "processed": result}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@bp.route("/mail/attachments/<client_name>/<user_id>/<int:year>/<int:month>", methods=["GET"])
def list_month_pdf_attachments(client_name, user_id, year, month):
    """Возвращает JSON со всеми PDF-вложениями за указанный месяц."""
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404

    try:
        mail_client = clients[client_name]["mail"]

        messages = mail_client.get_month_messages(user_id, year, month)
        result = []

        for msg in messages:
            pdfs = mail_client.get_pdf_attachments(user_id, msg["id"], save_dir="tmp/temp_pdfs")

            result.append({
                "message_id": msg["id"],
                "subject": msg.get("subject", ""),
                "receivedDateTime": msg.get("receivedDateTime", ""),
                "pdf_files": [os.path.basename(p) for p in pdfs],
            })

        return jsonify({"status": "success", "processed": result}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@bp.route("/mail/pdf_filtered/<client_name>/<user_id>/<int:year>/<int:month>", methods=["GET"])
def get_filtered_month_pdfs(client_name, user_id, year, month):
    """
    Возвращает список всех PDF-вложений за месяц без служебных файлов.
    Пример: /mail/pdf_filtered/sblgroup/v.pivavarchyk@sblgroup.pl/2024/9
    """
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404
    
    try:
        mail_client = clients[client_name]["mail"]

        messages = mail_client.get_filtered_month_pdfs(user_id, year, month)
        print(len(messages))
        result = []

        for msg in messages:
            pdfs = mail_client.get_pdf_attachments(user_id, msg["message_id"], save_dir="tmp/temp_pdfs")

            result.append({
                "message_id": msg["message_id"],
                "subject": msg.get("subject", ""),
                "receivedDateTime": msg.get("receivedDateTime", ""),
                "pdf_files": [os.path.basename(p) for p in pdfs],
            })

        return jsonify(
            {"status": "success", "processed": {
                "count": len(result), "attachments": result
            }}
        ), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# TODO: сохранять дубли файлов с префиксами
