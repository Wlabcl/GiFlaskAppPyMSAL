from flask import Blueprint, render_template
from flask_wtf.csrf import CSRFError
from app.my_clients._base_client import log_methods


error_handlers = Blueprint('error_handlers', __name__)

@log_methods
@error_handlers.app_errorhandler(404)
def page_not_found(error):
    return render_template('404.html', error=error), 404


@log_methods
@error_handlers.app_errorhandler(500)
def internal_error(error):
    return render_template('500.html', error=error), 500

@log_methods
@error_handlers.errorhandler(CSRFError)
def handle_csrf_error(e):
    return f'CSRF token is missing or invalid. {e}', 400