import sys
sys.path.insert(0, "scripts")
from dbutil import connect
con, _ = connect("geo")
env = "ST_MakeEnvelope(49.3, 61.2, 52.7, 63.3)"
con.execute("SET VARIABLE x1 = 49.3")
con.execute("SET VARIABLE y1 = 61.2")
con.execute("SET VARIABLE x2 = 52.7")
con.execute("SET VARIABLE y2 = 63.3")
envv = "ST_MakeEnvelope(getvariable('x1'), getvariable('y1'), getvariable('x2'), getvariable('y2'))"

tests = [
    ("1. id, литералы", f"SELECT id FROM record WHERE ST_Intersects(geom, {env})"),
    ("2. id, name, литералы", f"SELECT id, name FROM record WHERE ST_Intersects(geom, {env})"),
    ("3. id, name, lat, lon (обычные столбцы), литералы", f"SELECT id, name, lat, lon FROM record WHERE ST_Intersects(geom, {env})"),
    ("4. ST_Y/ST_X(geom), литералы", f"SELECT id, name, ST_Y(geom), ST_X(geom) FROM record WHERE ST_Intersects(geom, {env})"),
    ("5. как q03 (ST_Y/ST_X + ORDER BY), литералы", f"SELECT id, name, ST_Y(geom), ST_X(geom) FROM record WHERE ST_Intersects(geom, {env}) ORDER BY id"),
    ("6. id, getvariable", f"SELECT id FROM record WHERE ST_Intersects(geom, {envv})"),
    ("7. id, name, lat, lon, getvariable", f"SELECT id, name, lat, lon FROM record WHERE ST_Intersects(geom, {envv})"),
]
for title, sql in tests:
    p = "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall()).lower()
    print(title, "->", "ИНДЕКС ЕСТЬ" if "rtree index scan" in p else "seq scan")
