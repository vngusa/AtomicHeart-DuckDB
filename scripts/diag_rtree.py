import sys
sys.path.insert(0, "scripts")
from dbutil import connect

con, notes = connect("geo")
print("Замечания connect():", notes)
print("Индексы:", con.execute("SELECT index_name, sql FROM duckdb_indexes() WHERE index_name LIKE 'idx_%geom'").fetchall())
print("Настройки:", con.execute("SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%rtree%' OR name ILIKE '%index_scan%'").fetchall())

def plan(sql):
    return "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall())

def check(title, sql):
    p = plan(sql)
    print(f"{title}: RTREE_INDEX_SCAN = {'RTREE_INDEX_SCAN' in p}")

big = "ST_MakeEnvelope(49, 61, 53, 63.5)"
small = "ST_MakeEnvelope(50.7, 61.6, 51.0, 61.8)"
check("A. большое окно, ST_Intersects", f"SELECT id FROM record WHERE ST_Intersects(geom, {big})")
check("B. маленькое окно, ST_Intersects", f"SELECT id FROM record WHERE ST_Intersects(geom, {small})")
check("C. маленькое окно, ST_Within", f"SELECT id FROM record WHERE ST_Within(geom, {small})")
check("D. маленькое окно, WKT", "SELECT id FROM record WHERE ST_Intersects(geom, ST_GeomFromText('POLYGON((50.7 61.6, 50.7 61.8, 51.0 61.8, 51.0 61.6, 50.7 61.6))'))")
con.execute("SET index_scan_percentage = 1.0")
con.execute("SET index_scan_max_count = 100000")
check("E. большое окно + index_scan_percentage=1", f"SELECT id FROM record WHERE ST_Intersects(geom, {big})")
check("F. маленькое окно + index_scan_percentage=1", f"SELECT id FROM record WHERE ST_Intersects(geom, {small})")
print(con.execute("SELECT count(*) FROM record WHERE ST_Intersects(geom, " + small + ")").fetchone())
