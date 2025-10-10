from .error_handlers import error_handlers
from .test_bp import test_bp
# from .admin import admin_dashboard
# from .auto import auto


def register_blueprints(app):
    app.register_blueprint(error_handlers)
    app.register_blueprint(test_bp, url_prefix="/test_bp")
    # app.register_blueprint(auto, url_prefix='/auto')
    # app.register_blueprint(admin_dashboard, url_prefix='/admin')