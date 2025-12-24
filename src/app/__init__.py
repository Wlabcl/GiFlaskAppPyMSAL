from flask import Flask, render_template

from .auth import GraphAuth
from .config import PnPAppClientConfig
from .my_clients import TestClient, AdminClientSPO, CTHubAdminClient
from .blueprints import register_blueprints


clients = {}

def create_app():
    app = Flask(
        __name__,
        template_folder="templates"
    )
    global clients

    cfg = PnPAppClientConfig()
    auth = GraphAuth(cfg)

    clients[cfg.client_name] = {
        "test": TestClient(auth, cfg.base_url),
        "adminSPO": AdminClientSPO(auth, cfg.base_url),
        "ct_hub_admin": CTHubAdminClient(auth, cfg.base_url),
    }

    register_blueprints(app)


    # TODO: Убрать
    @app.route('/')
    def index():
        return render_template(
            'layout.html',
            url_pref={
                'Test': '/test_bp',
                # 'Admin': '/admin',
                # 'Auto': '/auto'
            },
        )
    
    return app
