import json
from flask import Blueprint, jsonify, request
from app.my_routes.base_route import BaseRoute


bp = Blueprint("user", __name__)

class SiteRoute(BaseRoute):
    
    # def __init__(self, client_name):
    #     super().__init__(client_name)

    pass




@bp.route("/user/<client_name>")
def get_users(client_name):
    if client_name not in clients:
        return jsonify({"status": "error", "errors": "unknown client"}), 404
    
    try:
        user_client = clients[client_name]["user"]

        data = user_client.get_users_with_select()
        return jsonify({"status": "success", "processed": data}), 200

    except Exception as e:
        return jsonify({"status": "error", "errors": str(e)}), 500