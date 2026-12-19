"""Подключение к DuckDB-базам проекта с одинаковыми настройками."""
import duckdb

from common import DB_DIR, DDL, DUCK_SETTINGS, split_statements


def db_path(variant):
    return DB_DIR / f"dataset_{variant}.duckdb"


def configure(con, variant):
    for k, v in DUCK_SETTINGS.items():
        con.execute(f"SET {k} = '{v}'" if isinstance(v, str) else f"SET {k} = {v}")
    if variant == "geo":
        con.execute("INSTALL spatial")
        con.execute("LOAD spatial")
        con.execute("SET geometry_always_xy = true")


def index_ddl(variant):
    """Команды CREATE INDEX из второй части DDL-файла."""
    text = (DDL / f"{variant}_schema.sql").read_text(encoding="utf-8")
    return split_statements(text.split("-- @@INDEXES", 1)[1])


def connect(variant):
    """Открывает базу и, если какого-то индекса нет (например, R-tree не восстановился
    при открытии файла), создаёт его заново. Возвращает (соединение, список замечаний)."""
    con = duckdb.connect(str(db_path(variant)))
    configure(con, variant)
    notes = []
    have = {r[0] for r in con.execute("SELECT index_name FROM duckdb_indexes()").fetchall()}
    for stmt in index_ddl(variant):
        name = stmt.split()[2]
        if name not in have:
            notes.append(f"индекс {name} отсутствовал после открытия файла, создан заново")
            con.execute(stmt)
    return con, notes
