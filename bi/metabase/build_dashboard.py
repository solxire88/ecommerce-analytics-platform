"""Build the Olist dashboard in Metabase through its REST API.

Safe to run again: existing items are updated, not duplicated.
"""
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests

GRID_WIDTH = 24
NAME = "Olist sales overview"
DATABASE_NAME = "Olist BigQuery"
BLUE = "#257de0"

# 2016 and the last months hold very few orders and would distort the trend
FULL_MONTHS = ("from mart_olist.mart_sales_summary "
               "where order_month >= date '2017-01-01' and total_orders >= 100")


@dataclass
class Card:
    name: str
    display: str
    sql: str
    row: int
    col: int
    width: int
    height: int
    settings: dict = field(default_factory=dict)


def chart(x, y, x_title, y_title):
    return {
        "graph.x_axis.title_text": x_title,
        "graph.y_axis.title_text": y_title,
        "graph.dimensions": [x],
        "graph.metrics": [y],
        "series_settings": {y: {"color": BLUE}},
    }


def money(column):
    return {"column_settings": {f'["name","{column}"]': {"prefix": "R$ ", "decimals": 0}}}


CARDS = [
    Card("Gross revenue", "scalar",
         "select sum(gross_revenue) as revenue from mart_olist.mart_sales_summary",
         0, 0, 6, 3, money("revenue")),
    Card("Orders", "scalar",
         "select sum(total_orders) as orders from mart_olist.mart_sales_summary",
         0, 6, 6, 3),
    Card("Customers", "scalar",
         "select count(*) as customers from mart_olist.mart_customer_intelligence",
         0, 12, 6, 3),
    Card("Average order value", "scalar",
         "select sum(gross_revenue) / sum(total_orders) as order_value "
         "from mart_olist.mart_sales_summary",
         0, 18, 6, 3, {"column_settings": {'["name","order_value"]': {"prefix": "R$ ", "decimals": 2}}}),
    Card("Gross revenue by month (from 2017)", "line",
         f"select order_month, gross_revenue {FULL_MONTHS} order by order_month",
         3, 0, 24, 6, chart("order_month", "gross_revenue", "Month", "Revenue (R$)")),
    Card("Orders by month (from 2017)", "line",
         f"select order_month, total_orders {FULL_MONTHS} order by order_month",
         9, 0, 12, 6, chart("order_month", "total_orders", "Month", "Orders")),
    Card("Average delivery days by order month", "line",
         f"select order_month, round(avg_delivery_days, 1) as delivery_days {FULL_MONTHS} "
         "order by order_month",
         9, 12, 12, 6, chart("order_month", "delivery_days", "Month", "Days")),
    Card("Top 10 categories by revenue (delivered orders)", "row",
         "select coalesce(product_category, 'unknown') as category, "
         "round(sum(total_revenue)) as revenue "
         "from mart_olist.mart_product_performance group by 1 order by 2 desc limit 10",
         15, 0, 12, 8, chart("category", "revenue", "Category", "Revenue (R$)")),
    Card("Top 10 states by customers", "row",
         "select customer_state as state, count(*) as customers "
         "from mart_olist.mart_customer_intelligence group by 1 order by 2 desc limit 10",
         15, 12, 12, 8, chart("state", "customers", "State", "Customers")),
    Card("Customers by order count segment", "bar",
         "select customer_segment as segment, count(*) as customers "
         "from mart_olist.mart_customer_intelligence group by 1 order by 2 desc",
         23, 0, 12, 6, {**chart("segment", "customers", "Segment", "Customers"), "graph.show_values": True}),
    Card("Customers by spend segment", "bar",
         "select value_segment as segment, count(*) as customers "
         "from mart_olist.mart_customer_intelligence group by 1 order by 2 desc",
         23, 12, 12, 6, {**chart("segment", "customers", "Segment", "Customers"), "graph.show_values": True}),
]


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


def ensure_database(mb, project, key_json):
    for database in mb.call("GET", "database")["data"]:
        if database["name"] == DATABASE_NAME:
            return database["id"]
    return mb.call("POST", "database", json={
        "engine": "bigquery-cloud-sdk",
        "name": DATABASE_NAME,
        "details": {
            "project-id": project,
            "service-account-json": key_json,
            "dataset-filters-type": "inclusion",
            "dataset-filters-patterns": "mart_olist",
        },
    })["id"]


def find_or_create(mb, path, name, payload):
    for item in mb.call("GET", path):
        if item["name"] == name and not item.get("archived"):
            return item["id"]
    return mb.call("POST", path, json=payload)["id"]


def build(mb, database_id):
    collection_id = find_or_create(mb, "collection", NAME, {"name": NAME})
    existing = {
        (item["model"], item["name"]): item["id"]
        for item in mb.call("GET", f"collection/{collection_id}/items")["data"]
    }

    dashcards = []
    for number, card in enumerate(CARDS, start=1):
        payload = {
            "name": card.name,
            "display": card.display,
            "collection_id": collection_id,
            "visualization_settings": card.settings,
            "dataset_query": {"type": "native", "database": database_id,
                              "native": {"query": card.sql}},
        }
        card_id = existing.get(("card", card.name))
        if card_id:
            mb.call("PUT", f"card/{card_id}", json=payload)
        else:
            card_id = mb.call("POST", "card", json=payload)["id"]
        dashcards.append({"id": -number, "card_id": card_id, "row": card.row, "col": card.col,
                          "size_x": card.width, "size_y": card.height})

    # Drop cards that were renamed or removed since the last run
    current = {card.name for card in CARDS}
    for (model, name), item_id in existing.items():
        if model == "card" and name not in current:
            mb.call("PUT", f"card/{item_id}", json={"archived": True})

    dashboard_id = existing.get(("dashboard", NAME)) or mb.call(
        "POST", "dashboard", json={"name": NAME, "collection_id": collection_id})["id"]
    mb.call("PUT", f"dashboard/{dashboard_id}", json={"dashcards": dashcards})
    return dashboard_id, [d["card_id"] for d in dashcards]


def main():
    required = ["GCP_PROJECT_ID", "METABASE_ADMIN_EMAIL", "METABASE_ADMIN_PASSWORD",
                "METABASE_BQ_KEY_FILE"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        sys.exit(f"Set these environment variables: {', '.join(missing)}")

    mb = Metabase(os.getenv("METABASE_URL", "http://localhost:3000"))
    mb.wait()
    mb.login(os.environ["METABASE_ADMIN_EMAIL"], os.environ["METABASE_ADMIN_PASSWORD"])
    database_id = ensure_database(mb, os.environ["GCP_PROJECT_ID"],
                                  Path(os.environ["METABASE_BQ_KEY_FILE"]).read_text())
    dashboard_id, card_ids = build(mb, database_id)

    failed = 0
    for card, card_id in zip(CARDS, card_ids):
        result = mb.call("POST", f"card/{card_id}/query")
        ok = result.get("status") == "completed"
        failed += not ok
        rows = result.get("data", {}).get("rows", [])
        print(f"{'ok  ' if ok else 'FAIL'} {card.name}: {len(rows)} rows, first {rows[:1]}"
              + ("" if ok else f" {str(result.get('error'))[:200]}"))
    print(f"Dashboard: {mb.url}/dashboard/{dashboard_id}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
