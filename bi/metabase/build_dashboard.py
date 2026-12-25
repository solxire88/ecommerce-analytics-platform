"""Build the Olist dashboards in Metabase through its REST API.

Safe to run again: existing items are updated, not duplicated.
"""
import os
import re
import sys
from pathlib import Path

from cards import FILTERS
from client import Metabase
from dashboards import DASHBOARDS

COLLECTION = "Olist analytics"
CHARTS_COLLECTION = "Charts"
OLD_COLLECTION = "Olist sales overview"     # built by earlier versions of this script
DATABASE_NAME = "Olist BigQuery"
NOTE_HEIGHT = 3


def filter_tags(sql):
    return re.findall(r"\{\{(\w+)\}\}", sql)


def mart_table(sql):
    return re.search(r"mart_olist\.(\w+)", sql)[1]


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


def card_payload(card, database_id, collection_id, fields):
    table = mart_table(card.sql)
    tags = {
        key: {
            "id": f"{key}-tag",
            "name": key,
            "display-name": FILTERS[key]["name"],
            "type": "dimension",
            "dimension": ["field", fields[table, key], None],
            "widget-type": FILTERS[key]["type"],
        }
        for key in filter_tags(card.sql)
    }
    return {
        "name": card.name,
        "display": card.display,
        "collection_id": collection_id,
        "visualization_settings": card.settings,
        "dataset_query": {"type": "native", "database": database_id,
                          "native": {"query": card.sql, "template-tags": tags}},
    }


def dashcard(number, card, card_id):
    row, col, width, height = card.position
    return {
        "id": -number, "card_id": card_id,
        "row": row, "col": col, "size_x": width, "size_y": height,
        "parameter_mappings": [
            {"parameter_id": key, "card_id": card_id,
             "target": ["dimension", ["template-tag", key]]}
            for key in filter_tags(card.sql)
        ],
    }


def note_dashcard(number, dashboard):
    bottom = max(card.position[0] + card.position[3] for card in dashboard.cards)
    return {
        "id": -number, "card_id": None,
        "row": bottom, "col": 0, "size_x": 24, "size_y": NOTE_HEIGHT,
        "visualization_settings": {
            "text": dashboard.note,
            "virtual_card": {"name": None, "display": "text", "dataset_query": {},
                             "visualization_settings": {}, "archived": False},
        },
    }


def parameters(dashboard):
    return [{"id": key, "slug": key, "sectionId": "date" if key == "order_date" else "string",
             **FILTERS[key]} for key in dashboard.filters]


def build(mb, database_id):
    needed = {(mart_table(card.sql), key)
              for dashboard in DASHBOARDS for card in dashboard.cards for key in filter_tags(card.sql)}
    fields = mb.field_ids(database_id, needed)

    collection_id = mb.find_or_create_collection(COLLECTION)
    charts_id = mb.find_or_create_collection(CHARTS_COLLECTION, collection_id)
    old_cards = mb.collection_items(charts_id, "card")
    old_dashboards = mb.collection_items(collection_id, "dashboard")

    built = []
    for dashboard in DASHBOARDS:
        dashcards = []
        for number, card in enumerate(dashboard.cards, start=1):
            card_id = mb.save("card", old_cards.pop(card.name, None),
                              card_payload(card, database_id, charts_id, fields))
            dashcards.append(dashcard(number, card, card_id))
        dashcards.append(note_dashcard(len(dashcards) + 1, dashboard))

        details = {"name": dashboard.name, "description": dashboard.description,
                   "collection_id": collection_id, "parameters": parameters(dashboard)}
        dashboard_id = mb.save("dashboard", old_dashboards.pop(dashboard.name, None), details)
        mb.call("PUT", f"dashboard/{dashboard_id}", json={"dashcards": dashcards})
        built.append((dashboard, dashboard_id))

    # Archive what is no longer defined in code. It stays in the Metabase trash.
    for model, leftovers in (("card", old_cards), ("dashboard", old_dashboards)):
        for item_id in leftovers.values():
            mb.call("PUT", f"{model}/{item_id}", json={"archived": True})
    for item in mb.call("GET", "collection"):
        if item["name"] == OLD_COLLECTION and not item.get("archived"):
            mb.call("PUT", f"collection/{item['id']}", json={"archived": True})
    return built


def check(mb, dashboard_id):
    """Run every card the way the dashboard does, with the default filters. Returns the failures."""
    detail = mb.call("GET", f"dashboard/{dashboard_id}")
    defaults = {p["id"]: p for p in detail["parameters"] if p.get("default")}
    failed = 0
    for item in detail["dashcards"]:
        if not item["card_id"]:
            continue
        values = [
            {"id": m["parameter_id"], "type": defaults[m["parameter_id"]]["type"],
             "value": defaults[m["parameter_id"]]["default"], "target": m["target"]}
            for m in item["parameter_mappings"] if m["parameter_id"] in defaults
        ]
        result = mb.call("POST", f"dashboard/{dashboard_id}/dashcard/{item['id']}/card/{item['card_id']}/query",
                         json={"parameters": values})
        rows = result.get("data", {}).get("rows", [])
        ok = result.get("status") == "completed" and len(rows) > 0
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {item['card']['name']}: {len(rows)} rows, first {rows[:1]}"
              + ("" if ok else f" {str(result.get('error'))[:200]}"))
    return failed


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
    failed = 0
    for dashboard, dashboard_id in build(mb, database_id):
        print(f"{dashboard.name}: {mb.url}/dashboard/{dashboard_id}")
        failed += check(mb, dashboard_id)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
