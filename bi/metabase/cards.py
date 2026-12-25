"""Building blocks for the dashboard definitions."""
from dataclasses import dataclass, field

BLUE, TEAL, AMBER, RED, GREY = "#257de0", "#2a9d8f", "#f2a33a", "#d1495b", "#9aa5b1"


@dataclass
class Card:
    name: str
    display: str        # Metabase chart type: scalar, line, bar, row, table
    position: tuple     # row, col, width, height on the 24-column grid
    sql: str
    settings: dict = field(default_factory=dict)


@dataclass
class Dashboard:
    name: str
    description: str
    filters: list       # keys of FILTERS
    cards: list
    note: str           # definitions shown at the bottom


# key = column name in the mart = {{tag}} in the SQL
FILTERS = {
    # The first and last months of the data are nearly empty, so the default skips them
    "order_date": {"name": "Order date", "type": "date/all-options",
                   "default": "2017-01-01~2018-08-31"},
    "customer_state": {"name": "Customer state", "type": "string/="},
    "product_category": {"name": "Product category", "type": "string/="},
    "seller_state": {"name": "Seller state", "type": "string/="},
}

MONEY = {"prefix": "R$ ", "decimals": 0}
MONEY_CENTS = {"prefix": "R$ ", "decimals": 2}
PERCENT = {"number_style": "percent", "decimals": 1}
COUNT = {"decimals": 0}
ONE_DECIMAL = {"decimals": 1}
TWO_DECIMALS = {"decimals": 2}


def columns(**formats):
    """Number format per result column."""
    return {"column_settings": {f'["name","{name}"]': fmt for name, fmt in formats.items()}}


def chart(x, series, x_title, y_title, fmt=None, stack=None, labels=False):
    """Settings for line, bar and row charts. `series` maps column -> (label, colour)."""
    settings = {
        "graph.dimensions": [x],
        "graph.metrics": list(series),
        "graph.x_axis.title_text": x_title,
        "graph.y_axis.title_text": y_title,
        "graph.show_values": labels,
        "series_settings": {c: {"title": t, "color": colour} for c, (t, colour) in series.items()},
    }
    if labels:
        settings["graph.label_value_formatting"] = "full"
    if stack:
        settings["stackable.stack_type"] = stack
    if fmt:
        # With 0 decimals Metabase rounds axis ticks too (1.2M shows as 1M), so only labels keep it
        if not labels and fmt.get("decimals") == 0:
            fmt = {key: value for key, value in fmt.items() if key != "decimals"}
        settings |= columns(**{c: fmt for c in series})
    return settings


def table(titles, **formats):
    """Settings for tables. `titles` maps column -> header."""
    settings = columns(**formats)["column_settings"]
    for column, title in titles.items():
        key = f'["name","{column}"]'
        settings[key] = {**settings.get(key, {}), "column_title": title}
    return {"column_settings": settings}
