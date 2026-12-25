"""Small client for the parts of the Metabase REST API used here."""
import sys
import time

import requests


class Metabase:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.session = requests.Session()

    def call(self, method, path, **kwargs):
        response = self.session.request(method, f"{self.url}/api/{path}", timeout=120, **kwargs)
        if not response.ok:
            sys.exit(f"{method} /api/{path} failed: {response.status_code} {response.text[:500]}")
        return response.json() if response.content else None

    def wait(self):
        for _ in range(60):
            try:
                if self.session.get(f"{self.url}/api/health", timeout=5).ok:
                    return
            except requests.RequestException:
                pass
            time.sleep(5)
        sys.exit(f"Metabase is not reachable at {self.url}")

    def login(self, email, password):
        properties = self.call("GET", "session/properties")
        if not properties.get("has-user-setup"):
            self.call("POST", "setup", json={
                "token": properties["setup-token"],
                "user": {"first_name": "Admin", "last_name": "User",
                         "email": email, "password": password},
                "prefs": {"site_name": "Olist", "allow_tracking": False},
            })
        token = self.call("POST", "session", json={"username": email, "password": password})["id"]
        self.session.headers["X-Metabase-Session"] = token

    def find_or_create_collection(self, name, parent_id=None):
        for item in self.call("GET", "collection"):
            if item["name"] == name and not item.get("archived") and item.get("parent_id") == parent_id:
                return item["id"]
        return self.call("POST", "collection", json={"name": name, "parent_id": parent_id})["id"]

    def collection_items(self, collection_id, model):
        items = self.call("GET", f"collection/{collection_id}/items",
                          params={"models": model, "limit": 500})["data"]
        return {item["name"]: item["id"] for item in items}

    def save(self, model, existing_id, payload):
        """Update the item if it exists, otherwise create it. Returns its id."""
        if existing_id:
            self.call("PUT", f"{model}/{existing_id}", json=payload)
            return existing_id
        return self.call("POST", model, json=payload)["id"]

    def field_ids(self, database_id, needed):
        """Ids of the (table, column) pairs in `needed`. Syncs the schema and waits for them to appear."""
        self.call("POST", f"database/{database_id}/sync_schema")
        for _ in range(60):
            tables = self.call("GET", f"database/{database_id}/metadata")["tables"]
            found = {(t["name"], f["name"]): f["id"] for t in tables for f in t["fields"]}
            if needed <= found.keys():
                return found
            time.sleep(5)
        sys.exit(f"Not found in the warehouse, run dbt first: {sorted(needed - found.keys())}")
