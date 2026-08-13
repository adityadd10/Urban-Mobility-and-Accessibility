"""Snowflake connection helper.

One place that knows how to connect, so every loader/query script just calls
`get_connection()`. Credentials come from `.env` (see `.env.example`) and are
never logged (see src/utilities/logging_config.py — nothing here passes
connection params to a logger).
"""
from __future__ import annotations

import snowflake.connector
from snowflake.connector import SnowflakeConnection

from src.utilities.config import env


def get_connection() -> SnowflakeConnection:
    account = env("SNOWFLAKE_ACCOUNT")
    user = env("SNOWFLAKE_USER")
    password = env("SNOWFLAKE_PASSWORD")
    if not all([account, user, password]):
        raise RuntimeError(
            "Missing Snowflake credentials. Set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, "
            "SNOWFLAKE_PASSWORD (and optionally SNOWFLAKE_WAREHOUSE/DATABASE/ROLE) in .env "
            "— copy .env.example to .env first if you haven't."
        )
    return snowflake.connector.connect(
        account=account,
        user=user,
        password=password,
        warehouse=env("SNOWFLAKE_WAREHOUSE", "URBAN_MOBILITY_WH"),
        database=env("SNOWFLAKE_DATABASE", "URBAN_MOBILITY_DB"),
        role=env("SNOWFLAKE_ROLE") or None,
        client_session_keep_alive=False,
    )
