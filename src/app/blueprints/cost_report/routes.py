from flask import Blueprint
from . import cost_report_bp
from .views import CostReportView
from .cost_report_service import CostReportClientService
from app.routes.base_route import BaseRoute
from app.logs.logger import log_methods


test_view = CostReportView()


@log_methods
class CostReportRoute(BaseRoute):
    """Маршруты для тестовых сценариев работы с Graph."""

    def _cost_report_service(self, method_name: str):
        """
        Универсальный исполнитель сервисных методов CostReportClientService.
        """
        try:
            client, err = self.get_client("test")
            if err: return err

            service = CostReportClientService(process_client=client)

            if not hasattr(service, method_name):
                return self.error(f"Метод '{method_name}' не найден в CostReportClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            return self.error(str(e))

    def cost_report(self):
        return self._cost_report_service("run")
    

@cost_report_bp.route('/')
def index():
    return test_view.index()

@cost_report_bp.route("/cost_report/<client_name>", methods=["GET"])
def forbuild_invoices_route(client_name):
    return CostReportRoute(client_name).cost_report()

