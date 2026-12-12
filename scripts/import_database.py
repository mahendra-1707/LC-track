"""Copy existing railway data to an empty, migrated PostgreSQL database."""
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg import sql
from dotenv import dotenv_values

TABLES = ("stations", "crossings", "trains", "train_schedules", "gate_status", "gate_history", "community_reports")
ROOT = Path(__file__).resolve().parent.parent


def main():
    local = dotenv_values(ROOT / ".env")
    remote_url = getpass("Paste the Render external database URL (input hidden): ").strip()
    if urlsplit(remote_url).scheme not in ("postgres", "postgresql"):
        raise SystemExit("Expected a PostgreSQL URL. No data was copied.")
    host = urlsplit(remote_url).hostname
    if not host or not host.endswith(".render.com"):
        raise SystemExit("Use the external database URL from Render. No data was copied.")
    if local.get("DATABASE_URL"):
        source = psycopg.connect(local["DATABASE_URL"], connect_timeout=15)
    else:
        source = psycopg.connect(host=local.get("DB_HOST", "localhost"), port=local.get("DB_PORT", "5432"), dbname=local.get("DB_NAME", "railway_gate_db"), user=local.get("DB_USER"), password=local.get("DB_PASSWORD"), connect_timeout=15)
    with source, psycopg.connect(remote_url, sslmode="require", connect_timeout=20) as destination:
        with source.cursor() as src, destination.cursor() as dst:
            src.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            # Hold locks through commit so concurrent writes cannot race the empty check.
            dst.execute(sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(sql.SQL(", ").join(sql.Identifier(t) for t in TABLES)))
            for table in TABLES:
                dst.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
                if dst.fetchone()[0]:
                    raise RuntimeError(f"Destination table {table} is not empty. Nothing was imported.")
            for table in TABLES:
                query = "SELECT column_name, data_type, udt_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position"
                src.execute(query, (table,)); source_columns = src.fetchall()
                dst.execute(query, (table,)); destination_columns = dst.fetchall()
                if not source_columns or source_columns != destination_columns:
                    raise RuntimeError(f"Schemas differ for {table}. Nothing was imported.")
                columns = sql.SQL(", ").join(sql.Identifier(row[0]) for row in source_columns)
                with source.cursor().copy(sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(columns, sql.Identifier(table))) as reader:
                    with destination.cursor().copy(sql.SQL("COPY {} ({}) FROM STDIN").format(sql.Identifier(table), columns)) as writer:
                        for block in reader:
                            writer.write(block)
                dst.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
                count = dst.fetchone()[0]
                dst.execute(sql.SQL("SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE(max(id), 1), count(*) > 0) FROM {}").format(sql.Identifier(table)), (f"public.{table}",))
                print(f"{table}: {count} records copied")
    print("Import committed. User accounts and sessions were not changed.")


if __name__ == "__main__":
    try:
        main()
    except (psycopg.Error, RuntimeError) as error:
        raise SystemExit(f"Import failed; the transaction was rolled back: {error}") from None
