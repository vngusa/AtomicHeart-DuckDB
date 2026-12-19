import sys
sys.path.insert(0, "scripts")
from dbutil import connect
con, _ = connect("geo")
small = "ST_MakeEnvelope(50.7, 61.6, 51.0, 61.8)"
for ratio in (0.075, 1.0):
    con.execute(f"SET rtree_index_scan_ratio = {ratio}")
    p = "\n".join(str(r[-1]) for r in con.execute(f"EXPLAIN SELECT id FROM record WHERE ST_Intersects(geom, {small})").fetchall())
    print("=== ratio", ratio, "===")
    for line in p.splitlines():
        if any(k in line for k in ("Scan", "Type", "Table", "Filter", "ST_", "Index", "rows")):
            print(line)
