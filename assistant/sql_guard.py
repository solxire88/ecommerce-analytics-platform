"""Safety check for model-written SQL: one read query over mart_olist only."""

import json

import duckdb
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

SCHEMA = "mart_olist"


class UnsafeQuery(ValueError):
    pass


def check_query(sql: str) -> str:
    """Return the SQL without a trailing ';', or raise UnsafeQuery."""
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except SqlglotError as error:
        raise UnsafeQuery(f"Could not parse the SQL: {error}") from error

    if len(statements) != 1 or statements[0] is None:
        raise UnsafeQuery("Send exactly one SELECT query.")
    query = statements[0]
    if not isinstance(query, (exp.Select, exp.SetOperation)):
        raise UnsafeQuery("Only SELECT queries are allowed.")

    cte_names = {cte.alias.lower() for cte in query.find_all(exp.CTE)}
    for table in query.find_all(exp.Table):
        allowed = isinstance(table.this, exp.Identifier) and not table.catalog and (
            table.db.lower() == SCHEMA or (not table.db and table.name.lower() in cte_names)
        )
        if not allowed:
            raise UnsafeQuery(
                f"Table not allowed: {table.sql(dialect='duckdb')}. "
                f"Read only from {SCHEMA}.<table>."
            )

    _check_as_duckdb(sql)
    return sql.strip().rstrip(";").rstrip()


def _check_as_duckdb(sql: str) -> None:
    """Check again on DuckDB's own parse tree, since DuckDB is what runs the query."""
    with duckdb.connect(config={"enable_external_access": False}) as con:
        # parses only, never runs the query
        text = con.execute("select json_serialize_sql(?::varchar)", [sql]).fetchone()[0]
    tree = json.loads(text)
    if tree["error"] or len(tree["statements"]) != 1:
        raise UnsafeQuery("Send exactly one SELECT query that DuckDB can parse.")
    _walk(tree["statements"][0], frozenset())


def _walk(node, ctes: frozenset) -> None:
    """Refuse any data source other than mart_olist tables and CTEs in scope."""
    if isinstance(node, list):
        for item in node:
            _walk(item, ctes)
        return
    if not isinstance(node, dict):
        return

    kind = node.get("type")
    if kind == "BASE_TABLE":
        # an unknown bare name would be read as a file or a system view
        in_scope = not node["schema_name"] and node["table_name"].lower() in ctes
        if node["catalog_name"] or not (node["schema_name"].lower() == SCHEMA or in_scope):
            raise UnsafeQuery(
                f"Table not allowed: {node['table_name']}. Read only from {SCHEMA}.<table>."
            )
    elif kind == "SHOW_REF":
        raise UnsafeQuery("DESCRIBE, SHOW and SUMMARIZE are not allowed.")
    elif kind == "TABLE_FUNCTION" and node["function"]["function_name"] != "unnest":
        raise UnsafeQuery(f"Table functions are not allowed. Read only from {SCHEMA}.<table>.")
    elif kind == "RECURSIVE_CTE_NODE":
        # only the recursive part may refer to itself
        _walk(node["left"], ctes)
        _walk(node["right"], ctes | {node["cte_name"].lower()})
        return

    # a CTE sees only the ones defined before it
    for entry in node.get("cte_map", {}).get("map", []):
        _walk(entry["value"], ctes)
        ctes = ctes | {entry["key"].lower()}
    for key, child in node.items():
        if key != "cte_map":
            _walk(child, ctes)
