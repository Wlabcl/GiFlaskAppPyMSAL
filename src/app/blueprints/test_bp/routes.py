from flask import Blueprint
from . import test_bp
from .views import TestView
from .test_service import TestClientService
from .admin_service import AdminClientService, CTHubAdminClientService
from app.routes.base_route import BaseRoute
from app.logs.logger import log_methods


test_view = TestView()


@log_methods
class TestRoute(BaseRoute):
    """Маршруты для тестовых сценариев работы с Graph."""

    def _run_test_service(self, method_name: str):
        try:
            client, err = self.get_client("test")
            if err: return err

            service = TestClientService(process_client=client)

            if not hasattr(service, method_name):
                return self.error(f"Метод '{method_name}' не найден в TestClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            return self.error(str(e))

    def _run_admin_service(self, method_name: str):
        try:
            client, err = self.get_client("adminSPO")
            if err: return err

            service = AdminClientService(process_client=client)

            if not hasattr(service, method_name):
                return self.error(f"Метод '{method_name}' не найден в AdminClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            return self.error(str(e))

    def _run_ct_hub_admin_service(self, method_name: str):
        try:
            client, err = self.get_client("ct_hub_admin")
            if err: return err

            service = CTHubAdminClientService(cth_process_client=client)

            if not hasattr(service, method_name):
                return self.error(f"Метод '{method_name}' не найден в CTHubAdminClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            return self.error(str(e))

    def run_test(self):
        return self._run_test_service("run")
    
    def run_admin(self):
        return self._run_admin_service("run")
        
    def run_ct_hub_admin(self):
        return self._run_ct_hub_admin_service("run")
    
    # ─────────────────────────────────────────────────────
    # Маршруты используют единый метод
    # ─────────────────────────────────────────────────────

    def get_ForBuild_invoices(self):
        return self._run_test_service("run_forbuild_invoce_parser")

    def get_workers_info_with_drive_data(self):
        return self._run_test_service("run_build_workers_info_with_drive_data")

    def get_locked_ew(self):
        return self._run_test_service("run_locking_ew_tables")



@test_bp.route("/test/<client_name>", methods=["GET"])
def test_route(client_name):
    return TestRoute(client_name).run_test()

@test_bp.route("/admin/<client_name>", methods=["GET"])
def admin_rout(client_name):
    return TestRoute(client_name).run_admin()

@test_bp.route("/CTadmin/<client_name>", methods=["GET"])
def ct_admin_rout(client_name):
    return TestRoute(client_name).run_ct_hub_admin()



# +
@test_bp.route('/')
def index():
    return test_view.index()
# +
@test_bp.route("/forbuild/<client_name>", methods=["GET"])
def forbuild_invoices_route(client_name):
    return TestRoute(client_name).get_ForBuild_invoices()
# +
@test_bp.route("/workers/<client_name>", methods=["GET"])
def workers_info_route(client_name):
    return TestRoute(client_name).get_workers_info_with_drive_data()
# +
@test_bp.route("/lockedew/<client_name>", methods=["GET"])
def locking_ew_tables_route(client_name):
    return TestRoute(client_name).get_locked_ew()

