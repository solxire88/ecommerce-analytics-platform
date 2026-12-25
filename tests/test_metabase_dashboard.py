import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bi" / "metabase"))

from build_dashboard import CARDS, GRID_WIDTH  # noqa: E402


def test_card_names_are_unique():
    names = [card.name for card in CARDS]
    assert len(names) == len(set(names))


def test_cards_fit_grid_without_overlap():
    used = set()
    for card in CARDS:
        assert card.col + card.width <= GRID_WIDTH
        cells = {(r, c) for r in range(card.row, card.row + card.height)
                 for c in range(card.col, card.col + card.width)}
        assert not used & cells, card.name
        used |= cells


def test_queries_read_only_the_mart_dataset():
    for card in CARDS:
        assert "mart_olist." in card.sql
        assert "raw_olist" not in card.sql and "stg_olist" not in card.sql
