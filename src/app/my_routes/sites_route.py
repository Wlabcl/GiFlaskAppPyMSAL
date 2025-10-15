import json
from flask import Blueprint, jsonify, request
from app.my_routes.base_route import BaseRoute


bp = Blueprint("site", __name__)

class SiteRoute(BaseRoute):
    
    # def __init__(self, client_name):
    #     super().__init__(client_name)

    pass


@bp.route("/sites/<client_name>", methods=["GET"])
def get_sites(client_name):
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404
    
    try:
        site_client = clients[client_name]["site"]
        data = site_client.get_sites(as_dataframe=False)
        return jsonify({"status": "success", "processed": data}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@bp.route("/work_sites/<client_name>", methods=["GET"])
def get_work_sites(client_name):
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404
    df = (
        clients[client_name]["site"]
        .get_sites()
        .query("name.notna() and name.str.strip() != '' and isPersonalSite == False")
        [["name", "id", "webUrl"]]
    )
    
    data = df.to_dict(orient="records")
    return jsonify({"status": "success", "processed": data}), 200

@bp.route("/site/<client_name>/<site_id>/<list_id>", methods=["GET"])
def get_site_list_items_data(client_name, site_id, list_id):
    if client_name not in clients:
        return jsonify({"status": "error", "errors": "unknown client"}), 404
    try:
        site_client = clients[client_name]["site"]
        
        df = site_client.get_site_list_items(site_id, list_id)
        data = df

        return jsonify({"status": "success", "processed": data}), 200
    except Exception as e:
        return jsonify({"status": "error", "errors": str(e)}), 500

@bp.route("/site/drive/<client_name>/<site_id>/<drive_id>", methods=["GET"])
def get_site_drive_items_data(client_name, site_id, drive_id):
    if client_name not in clients:
        return jsonify({"status": "error", "errors": "unknown client"}), 404
    try:
        site_client = clients[client_name]["site"]

        df = site_client.get_drive_items(site_id, drive_id)
        data = df

        return jsonify({"status": "success", "processed": data}), 200
    except Exception as e:
        return jsonify({"status": "error", "errors": str(e)}), 500

@bp.route("/site/item/<client_name>/<site_id>/<list_id>/<item_id>", methods=["GET"])
def get_site_list_item(client_name, site_id, list_id, item_id):
    if client_name not in clients:
        return jsonify({"error": "unknown client"}), 404
    try:
        data = clients[client_name]["site"].get_site_list_item(site_id, list_id, item_id, as_dataframe=False)
        return jsonify({"status": "success", "processed": data}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
