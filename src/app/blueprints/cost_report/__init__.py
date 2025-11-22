from flask import Blueprint, current_app, url_for
from app.clients_config import CLIENTS

cost_report_bp = Blueprint(
    name='cost_report',
    import_name=__name__,
    template_folder='templates'
)

from . import routes


def get_blueprint_paths(app, blueprint):
    """
    Возвращает словарь маршрутов blueprints,
    автоматически подставляя client_name в URL, если он нужен.
    """
    routes = {}
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith(blueprint.name + '.'):
            endpoint = rule.endpoint.split('.')[-1]

            # Если роут содержит параметр <client_name>, создаём URL для каждого клиента
            if '<client_name>' in str(rule):
                routes[endpoint] = [
                    {
                        "client": name,
                        "url": url_for(rule.endpoint, client_name=name)
                    }
                    for name in CLIENTS.keys()
                ]
            else:
                routes[endpoint] = url_for(rule.endpoint)

    return routes


@cost_report_bp.context_processor
def inject_title():
    url_pref = get_blueprint_paths(current_app, cost_report_bp)
    return {
        'title': 'Cost Report',
        'url_pref': url_pref,
    }