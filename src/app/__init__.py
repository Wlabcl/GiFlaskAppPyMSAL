from flask import Flask
from app.config import CLIENTS, GRAPH_BASE_URL
from app.auth import GraphAuth
from app.clients.site_client import SiteClient
from app.clients.mail_client import MailClient
from app.clients.users_client import UsersClient
from app.routes import register_blueprints


clients = {}

def create_app():
    app = Flask(__name__)
    global clients

    for name, cfg in CLIENTS.items():
        auth = GraphAuth(cfg["CLIENT_ID"], cfg["CLIENT_SECRET"], cfg["TENANT_ID"])
        clients[name] = {
            "site": SiteClient(auth, base_url=GRAPH_BASE_URL),
            "mail": MailClient(auth, base_url=GRAPH_BASE_URL),
            "user": UsersClient(auth, base_url=GRAPH_BASE_URL),
        }

    register_blueprints(app)
    return app
