"""Load documents by running a query against a PostgreSQL database."""
from __future__ import annotations

from typing import Iterable, List, Optional

from src.ingestion.base import RawDocument


class PostgresLoader:
    def __init__(self, dsn: str):
        """dsn e.g. postgresql://user:password@host:5432/dbname"""
        self.dsn = dsn

    def load(
        self,
        query: str,
        text_columns: Optional[List[str]] = None,
        id_column: Optional[str] = None,
        **kwargs,
    ) -> Iterable[RawDocument]:
        try:
            import psycopg2
            import psycopg2.extras
        except ImportError as e:
            raise ImportError(
                "psycopg2-binary is required for Postgres ingestion. Install with `pip install psycopg2-binary`."
            ) from e

        conn = psycopg2.connect(self.dsn)
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query)
                for row in cur:
                    row = dict(row)
                    cols = text_columns or [k for k, v in row.items() if isinstance(v, str)]
                    text_parts = [str(row[c]) for c in cols if row.get(c)]
                    text = "\n".join(text_parts).strip()
                    if not text:
                        continue
                    metadata = {k: v for k, v in row.items() if k not in cols}
                    metadata["source_type"] = "postgres"
                    source_id = str(row.get(id_column, "")) if id_column else None
                    yield RawDocument(text=text, metadata=metadata, source_id=source_id or "")
        finally:
            conn.close()
