import sys, time, statistics
sys.path.insert(0, "scripts")
from dbutil import connect
con, _ = connect("geo")

windows = {
    "мини 0.1x0.05": (50.78, 61.65, 50.88, 61.70),
    "малое 0.3x0.2": (50.7, 61.6, 51.0, 61.8),
    "среднее 1x0.5": (50.3, 61.4, 51.3, 61.9),
    "q03 3.4x2.1": (49.3, 61.2, 52.7, 63.3),
}

def run(sql):
    p = "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall()).lower()
    idx = "rtree index scan" in p
    ts = []
    for _ in range(7):
        t = time.perf_counter()
        n = len(con.execute(sql).fetchall())
        ts.append((time.perf_counter() - t) * 1000)
    return idx, n, statistics.median(ts[2:])

print("ratio | окно | индекс | строк | медиана мс")
for ratio in (0.075, 0.25, 1.0):
    con.execute(f"SET rtree_index_scan_ratio = {ratio}")
    for name, (x1, y1, x2, y2) in windows.items():
        sql = f"SELECT id, name, lat, lon FROM record WHERE ST_Intersects(geom, ST_MakeEnvelope({x1}, {y1}, {x2}, {y2}))"
        idx, n, ms = run(sql)
        print(f"{ratio} | {name} | {'ДА' if idx else 'нет'} | {n} | {ms:.1f}")
