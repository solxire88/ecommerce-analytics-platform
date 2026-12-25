import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bi" / "metabase"))

from cards import FILTERS  # noqa: E402
from dashboards import DASHBOARDS  # noqa: E402

GRID_WIDTH = 24
SERVING = ROOT / "transformation" / "dbt" / "models" / "marts" / "serving"
CARDS = [card for dashboard in DASHBOARDS for card in dashboard.cards]


def by_name(item):
    return item.name


def test_names_are_unique():
    # The build script finds existing items by name
    for names in ([d.name for d in DASHBOARDS], [c.name for c in CARDS]):
        assert len(names) == len(set(names))


@pytest.mark.parametrize("dashboard", DASHBOARDS, ids=by_name)
def test_cards_fit_grid_without_overlap(dashboard):
    used = set()
    for card in dashboard.cards:
        row, col, width, height = card.position
        assert col + width <= GRID_WIDTH, card.name
        cells = {(r, c) for r in range(row, row + height) for c in range(col, col + width)}
        assert not used & cells, card.name
        used |= cells


@pytest.mark.parametrize("card", CARDS, ids=by_name)
def test_query_reads_one_existing_mart(card):
    tables = set(re.findall(r"`([\w.]+)`", card.sql))
    assert len(tables) == 1, "field filters need exactly one table, in backticks"
    dataset, table = tables.pop().split(".")
    assert dataset == "mart_olist"
    assert (SERVING / f"{table}.sql").exists()


@pytest.mark.parametrize("dashboard", DASHBOARDS, ids=by_name)
def test_filters_are_declared_optional_and_used(dashboard):
    used = set()
    for card in dashboard.cards:
        tags = re.findall(r"\{\{(\w+)\}\}", card.sql)
        assert len(tags) == len(re.findall(r"\[\[and \{\{\w+\}\}\]\]", card.sql)), card.name
        used |= set(tags)
    assert used == set(dashboard.filters)
    assert used <= FILTERS.keys()


@pytest.mark.parametrize("card", CARDS, ids=by_name)
def test_chart_columns_are_in_the_query(card):
    for column in card.settings.get("graph.dimensions", []) + card.settings.get("graph.metrics", []):
        assert re.search(rf"\b{column}\b", card.sql)
