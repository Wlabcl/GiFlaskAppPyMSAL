from .base_client import GraphBaseClient, log_methods

@log_methods
class UsersClient(GraphBaseClient):
    def resource(self):
        return "users"

    def get_users_with_select(self):
        resp = self.get(f"/{self.resource()}?$select=id,displayName")
        data = resp.json().get("value", [])

        print(len(data))
        return data

    def get_user(self, user_id: str):
        return self.get(f"/{self.resource()}/{user_id}").json()
