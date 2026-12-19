#!/usr/bin/env python3
"""
Создаёт две базы DuckDB (db/dataset_geo.duckdb и db/dataset_nogeo.duckdb), загружает
data/*.csv, строит индексы, обновляет статистику и замеряет время и размер.
Результат: results/load_stats.json
"""
import json
import time
from pathlib import Path

import duckdb

from common import DATA, DB_DIR, DDL, DUCK_SETTINGS, RESULTS, split_statements, utf8_stdout
from dbutil import configure, db_path

TYPES = {
    "records.csv": "{'id':'VARCHAR','type_id':'INTEGER','place_id':'INTEGER','faction_id':'INTEGER',"
                   "'category_id':'INTEGER','appearance_id':'INTEGER','image_id':'INTEGER','name':'VARCHAR',"
                   "'name_orig':'VARCHAR','description':'VARCHAR','danger':'SMALLINT','lat':'DOUBLE','lon':'DOUBLE'}",
    "reference.csv": "{'table_name':'VARCHAR','id':'INTEGER','name':'VARCHAR','parent_id':'INTEGER'}",
    "record_ability.csv": "{'record_id':'VARCHAR','ability_id':'INTEGER'}",
    "place.csv": "{'id':'INTEGER','name':'VARCHAR','lat':'DOUBLE','lon':'DOUBLE'}",
    "image.csv": "{'id':'INTEGER','filename':'VARCHAR','source_url':'VARCHAR'}",
    "municipality.csv": "{'id':'INTEGER','name':'VARCHAR','place_id':'INTEGER','min_lat':'DOUBLE','max_lat':'DOUBLE',"
                        "'min_lon':'DOUBLE','max_lon':'DOUBLE','wkt':'VARCHAR'}",
}


def src(name):
    p = (DATA / name).as_posix().replace("'", "''")
    return f"read_csv('{p}', header=true, delim=',', quote='\"', escape='\"', columns={TYPES[name]})"


def load_statements(variant):
    geo = variant == "geo"
    ref = src("reference.csv")
    s = []
    for t in ("record_type", "category", "appearance", "ability"):
        s.append(f"INSERT INTO {t} SELECT id, name FROM {ref} WHERE table_name = '{t}' ORDER BY id")
    # фракции: сначала корневые, потом подфракции (проверка внешнего ключа на саму таблицу)
    s.append(f"INSERT INTO faction SELECT id, name, parent_id FROM {ref} WHERE table_name = 'faction' AND parent_id IS NULL ORDER BY id")
    s.append(f"INSERT INTO faction SELECT id, name, parent_id FROM {ref} WHERE table_name = 'faction' AND parent_id IS NOT NULL ORDER BY id")
    s.append(f"INSERT INTO image SELECT id, filename, source_url FROM {src('image.csv')} ORDER BY id")
    if geo:
        s.append(f"INSERT INTO place SELECT id, name, lat, lon, ST_Point(lon, lat) FROM {src('place.csv')} ORDER BY id")
        s.append(f"INSERT INTO municipality SELECT id, name, place_id, ST_GeomFromText(wkt) FROM {src('municipality.csv')} ORDER BY id")
        s.append("INSERT INTO record SELECT id, type_id, place_id, faction_id, category_id, appearance_id, image_id, "
                 f"name, name_orig, description, danger, lat, lon, ST_Point(lon, lat) FROM {src('records.csv')} ORDER BY id")
    else:
        s.append(f"INSERT INTO place SELECT id, name, lat, lon FROM {src('place.csv')} ORDER BY id")
        s.append("INSERT INTO municipality SELECT id, name, place_id, min_lat, max_lat, min_lon, max_lon "
                 f"FROM {src('municipality.csv')} ORDER BY id")
        s.append("INSERT INTO record SELECT id, type_id, place_id, faction_id, category_id, appearance_id, image_id, "
                 f"name, name_orig, description, danger, lat, lon FROM {src('records.csv')} ORDER BY id")
    s.append(f"INSERT INTO record_ability SELECT record_id, ability_id FROM {src('record_ability.csv')}")
    return s


def load_variant(variant):
    path = db_path(variant)
    DB_DIR.mkdir(exist_ok=True)
    for suffix in ("", ".wal"):
        Path(str(path) + suffix).unlink(missing_ok=True)

    text = (DDL / f"{variant}_schema.sql").read_text(encoding="utf-8")
    part_tables, part_indexes = text.split("-- @@INDEXES", 1)
    st = {"variant": variant, "duckdb_version": duckdb.__version__, "settings": DUCK_SETTINGS}

    con = duckdb.connect(str(path))
    configure(con, variant)
    t = time.perf_counter()
    for stmt in split_statements(part_tables):
        con.execute(stmt)
    st["ddl_s"] = round(time.perf_counter() - t, 3)

    t = time.perf_counter()
    for stmt in load_statements(variant):
        con.execute(stmt)
    st["load_s"] = round(time.perf_counter() - t, 3)

    t = time.perf_counter()
    errors = []
    for stmt in split_statements(part_indexes):
        t1 = time.perf_counter()
        try:
            con.execute(stmt)
        except Exception as e:  # noqa: BLE001
            errors.append({"statement": stmt, "error": str(e)})
        st.setdefault("index_times_s", {})[stmt.split()[2]] = round(time.perf_counter() - t1, 3)
    st["index_s"] = round(time.perf_counter() - t, 3)
    st["index_errors"] = errors

    t = time.perf_counter()
    con.execute("ANALYZE")
    st["analyze_s"] = round(time.perf_counter() - t, 3)
    con.execute("CHECKPOINT")
    st["total_s"] = round(st["ddl_s"] + st["load_s"] + st["index_s"] + st["analyze_s"], 3)

    st["rows"] = {t_: con.execute(f"SELECT count(*) FROM {t_}").fetchone()[0]
                  for t_ in ("record_type", "category", "faction", "appearance", "ability", "image",
                             "place", "municipality", "record", "record_ability")}
    cur = con.execute("PRAGMA database_size")
    st["pragma_database_size"] = dict(zip([d[0] for d in cur.description], [str(x) for x in cur.fetchone()]))
    st["indexes"] = [r[0] for r in con.execute("SELECT index_name FROM duckdb_indexes() ORDER BY 1").fetchall()]
    if variant == "geo":
        st["spatial_extension_version"] = con.execute(
            "SELECT extension_version FROM duckdb_extensions() WHERE extension_name = 'spatial'").fetchone()[0]
        bad = con.execute("SELECT count(*) FROM record WHERE ST_X(geom) <> lon OR ST_Y(geom) <> lat").fetchone()[0]
        st["geom_mismatch_rows"] = bad
    st["data_md5"] = con.execute(
        "SELECT md5(string_agg(id || '|' || name || '|' || CAST(lat AS VARCHAR) || '|' || CAST(lon AS VARCHAR), ';' ORDER BY id)) "
        "FROM record").fetchone()[0]
    con.close()
    st["file_size_bytes"] = path.stat().st_size
    print(f"[{variant}] загрузка {st['load_s']} с, индексы {st['index_s']} с, ANALYZE {st['analyze_s']} с, "
          f"размер файла {st['file_size_bytes'] / 1e6:.1f} МБ, строк в record: {st['rows']['record']}")
    for e in errors:
        print("  ОШИБКА ИНДЕКСА:", e["statement"], "->", e["error"])
    return st


def main():
    utf8_stdout()
    stats = {v: load_variant(v) for v in ("geo", "nogeo")}
    stats["same_logical_data"] = stats["geo"]["data_md5"] == stats["nogeo"]["data_md5"]
    print("Логические данные в обеих базах совпадают:", stats["same_logical_data"])
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "load_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
