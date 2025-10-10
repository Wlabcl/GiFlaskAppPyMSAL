from flask import Flask, render_template

from app.auth import GraphAuth
from app.clients_config import CLIENTS, GRAPH_BASE_URL

from app.my_clients.site_client import SiteClient
from app.my_clients.mail_client import MailClient
from app.my_clients.users_client import UsersClient

from .blueprints import register_blueprints


clients = {}

def create_app():
    app = Flask(
        __name__,
        template_folder="templates"
    )
    global clients

    for name, cfg in CLIENTS.items():
        auth = GraphAuth(cfg["CLIENT_ID"], cfg["CLIENT_SECRET"], cfg["TENANT_ID"])
        clients[name] = {
            "site": SiteClient(auth, base_url=GRAPH_BASE_URL),
            "mail": MailClient(auth, base_url=GRAPH_BASE_URL),
            "user": UsersClient(auth, base_url=GRAPH_BASE_URL),
        }

    register_blueprints(app)


    # TODO: Убрать
    @app.route('/')
    def index():
        return render_template(
            'layout.html',
            url_pref={
                'Test': '/test_bp',
                'Admin': '/admin',
                'Auto': '/auto'
            },
        )
    
    return app
