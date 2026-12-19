import sys, time, statistics
sys.path.insert(0, "scripts")
from dbutil import connect
con, _ = connect("geo")
lon0, lat0 = 50.83, 61.67
env = "ST_MakeEnvelope(50.8168, 61.6610, 50.8432, 61.6790)"
pt = f"ST_Point({lon0}, {lat0})"
tests = {
 "A. как сейчас (geom в расстоянии)": f"SELECT d.id FROM (SELECT r.id, ST_Distance_Sphere(r.geom, {pt}) AS dist_m FROM record r WHERE ST_Intersects(r.geom, {env})) d WHERE d.dist_m <= 1000",
 "B. расстояние от точки из lat/lon": f"SELECT d.id FROM (SELECT r.id, ST_Distance_Sphere(ST_Point(r.lon, r.lat), {pt}) AS dist_m FROM record r WHERE ST_Intersects(r.geom, {env})) d WHERE d.dist_m <= 1000",
 "C. CTE: сначала индекс, потом расстояние": f"WITH c AS (SELECT r.id, r.lat, r.lon FROM record r WHERE ST_Intersects(r.geom, {env})) SELECT id FROM c WHERE ST_Distance_Sphere(ST_Point(lon, lat), {pt}) <= 1000",
 "D. подзапрос IN": f"SELECT r.id FROM record r WHERE r.id IN (SELECT id FROM record WHERE ST_Intersects(geom, {env})) AND ST_Distance_Sphere(r.geom, {pt}) <= 1000",
}
for name, sql in tests.items():
    p = "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall()).lower()
    ts = []
    for i in range(7):
        t = time.perf_counter(); n = len(con.execute(sql).fetchall()); ts.append((time.perf_counter() - t) * 1000)
    print(name, "| индекс:", "ДА" if "rtree index scan" in p else "нет", "| строк", n, "| мс", round(statistics.median(ts[2:]), 1))
