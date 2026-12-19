#!/usr/bin/env python3
"""
Эксперимент: когда R-tree в DuckDB spatial выгоден.
Запрос «записи в окне карты вокруг центра Сыктывкара» выполняется для окон разного размера тремя способами:
  index     - ST_Intersects(geom, окно), rtree_index_scan_ratio = 1.0 (R-tree доступен всегда)
  seq_geom  - ST_Intersects(ST_Point(lon, lat), окно): геометрия строится на лету, индекс применить нельзя
  seq_cols  - lat BETWEEN ... AND lon BETWEEN ...: обычные числовые столбцы (как в nogeo)
Использованный способ проверяется по плану EXPLAIN (колонка plan_index).
Результат: results/index_experiment.csv
"""
import csv
import statistics
import time

from common import RESULTS, utf8_stdout
from dbutil import connect

LAT0, LON0 = 61.67, 50.83
HALF = [(0.005, 0.0025), (0.01, 0.005), (0.015, 0.0075), (0.02, 0.01), (0.03, 0.015), (0.05, 0.025),
        (0.1, 0.05), (0.2, 0.1), (0.5, 0.25), (1.0, 0.5), (1.7, 1.05)]
WARM, RUNS = 2, 5


def sql_for(mode, x1, y1, x2, y2):
    env = f"ST_MakeEnvelope({x1}, {y1}, {x2}, {y2})"
    if mode == "index":
        where = f"ST_Intersects(r.geom, {env})"
    elif mode == "seq_geom":
        where = f"ST_Intersects(ST_Point(r.lon, r.lat), {env})"
    else:
        where = f"r.lat BETWEEN {y1} AND {y2} AND r.lon BETWEEN {x1} AND {x2}"
    return f"SELECT r.id, r.name, r.lat, r.lon FROM record AS r WHERE {where}"


def main():
    utf8_stdout()
    rows = []
    con, _ = connect("geo")
    con.execute("SET rtree_index_scan_ratio = 1.0")
    for hx, hy in HALF:
        for mode in ("index", "seq_geom", "seq_cols"):
            sql = sql_for(mode, LON0 - hx, LAT0 - hy, LON0 + hx, LAT0 + hy)
            plan = "\n".join(str(r[-1]) for r in con.execute("EXPLAIN " + sql).fetchall()).lower()
            uses = "rtree index scan" in plan
            ts = []
            for i in range(WARM + RUNS):
                t = time.perf_counter()
                n = len(con.execute(sql).fetchall())
                if i >= WARM:
                    ts.append((time.perf_counter() - t) * 1000)
            rows.append([f"{2 * hx:g}x{2 * hy:g}", n, mode, int(uses), round(statistics.median(ts), 2)])
            print(rows[-1], flush=True)
    con.close()
    with open(RESULTS / "index_experiment.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["window_deg", "rows", "mode", "plan_index", "median_ms"])
        w.writerows(rows)
    print("results/index_experiment.csv")


if __name__ == "__main__":
    main()
