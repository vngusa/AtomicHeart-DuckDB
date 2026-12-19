import sys
sys.path.insert(0, "scripts")
from dbutil import connect
con, _ = connect("geo")

def has_rtree(sql):
    p = "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall())
    return "RTREE_INDEX_SCAN" in p

small = "ST_MakeEnvelope(50.7, 61.6, 51.0, 61.8)"
big = "ST_MakeEnvelope(49, 61, 53, 63.5)"
for ratio in (0.075, 0.25, 0.5, 1.0):
    con.execute(f"SET rtree_index_scan_ratio = {ratio}")
    print(ratio, "малое окно:", has_rtree(f"SELECT id FROM record WHERE ST_Intersects(geom, {small})"),
          "| большое окно:", has_rtree(f"SELECT id FROM record WHERE ST_Intersects(geom, {big})"))
