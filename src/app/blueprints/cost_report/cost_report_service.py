from app.logs.logger import log_methods, logger

# TODO: add new client
from app.my_clients import AdminClientSPO



@log_methods
class CostReportClientService:
    def __init__(self, process_client: AdminClientSPO):
        """
        Args:
            process_client (AdminClientSPO): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client
        self.client.set_resource("sites")

    def run(self):
        data = self.main()

        return data

    def main(self):
        pass

