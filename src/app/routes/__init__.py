# from app.routes.sites import bp as sites_bp
# from app.routes.mail import bp as mail_bp
# from app.routes.users import bp as users_bp
from app.routes.test_route import bp as test_bp

def register_blueprints(app):
    # app.register_blueprint(sites_bp)
    # app.register_blueprint(mail_bp)
    # app.register_blueprint(users_bp)
    app.register_blueprint(test_bp)

