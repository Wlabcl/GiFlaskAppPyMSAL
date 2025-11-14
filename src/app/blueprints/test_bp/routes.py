from flask import Blueprint
from . import test_bp
from .views import TestView
from .test_service import TestClientService, AdminClientService
from .admin_client_service import AdminClientService
from app.routes.base_route import BaseRoute
from app.logs.logger import log_methods


test_view = TestView()


@log_methods
class TestRoute(BaseRoute):
    """Маршруты для тестовых сценариев работы с Graph."""

    def _run_service(self, method_name: str):
        """
        Универсальный исполнитель сервисных методов TestClientService.
        """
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
                return self.error(f"Метод '{method_name}' не найден в TestClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            return self.error(str(e))

    def run_test(self):
        return self._run_service("run")
    
    def run_admin(self):
        return self._run_admin_service("run")
    
    # ─────────────────────────────────────────────────────
    # Маршруты используют единый метод
    # ─────────────────────────────────────────────────────

    def get_ForBuild_invoices(self):
        return self._run_service("run_forbuild_invoce_parser")

    def get_workers_info_with_drive_data(self):
        return self._run_service("run_build_workers_info_with_drive_data")

    def get_locked_ew(self):
        return self._run_service("run_locking_ew_tables")

    def create_hr_lists(self):
        try:
            site_id="sblgroupspzoo.sharepoint.com,81c65e92-53c5-4a19-8afd-dd44e479aa41,93327250-5859-4a4c-8602-790a2eeb3ae8"
            
            client, err = self.get_client("site")
            if err: return err

            lookup_refs = client.create_reference_lists(site_id)
            pracownicy_id = client.create_employees_list(site_id, lookup_refs)
            print(f"Pracownicy list ID: {pracownicy_id}")

            return self.success(pracownicy_id)#.to_dict(orient="records"))
        except Exception as e:
            return self.error(e)

@test_bp.route("/test/<client_name>", methods=["GET"])
def test_route(client_name):
    return TestRoute(client_name).run_test()

@test_bp.route("/admin/<client_name>", methods=["GET"])
def admin_rout(client_name):
    return TestRoute(client_name).run_admin()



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



@test_bp.route("/newlists/<client_name>", methods=["GET"])
def create_hr_lists_route(client_name):
    return TestRoute(client_name).create_hr_lists()

@test_bp.route("/service/<client_name>", defaults={"action": "run_forbuild_invoce_parser"})
@test_bp.route("/service/<client_name>/<action>", methods=["GET"])
def dynamic_service_route(client_name, action):
    """
    Универсальный маршрут для вызова сервисов:
    - /service/DefaultClient → run_forbuild_invoce_parser
    - /service/DefaultClient/run_locking_ew_tables → run_locking_ew_tables
    """
    return TestRoute(client_name)._run_service(action)


