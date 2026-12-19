#!/usr/bin/env python3
"""
Эталонный расчёт числа строк для каждого запроса (numpy по data/*.csv, без СУБД).
Нужен для проверки, что запросы возвращают непустой и правильный результат:
run_benchmark.py сравнивает число строк из DuckDB с этими значениями.
Результат: queries/expected_rows.json
"""
import csv
import json

import numpy as np

from common import DATA, QUERIES, manifest, query_params, utf8_stdout


def read(name):
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def hav(lat1, lon1, lat2, lon2, R):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def main():
    utf8_stdout()
    man = manifest()
    R = man["earth_radius_m"]
    rec = read("records.csv")
    lat = np.array([float(r["lat"]) for r in rec])
    lon = np.array([float(r["lon"]) for r in rec])
    typ = np.array([int(r["type_id"]) for r in rec])
    fac = np.array([int(r["faction_id"]) for r in rec])
    plc = np.array([int(r["place_id"]) for r in rec])
    ref = {}
    for r in read("reference.csv"):
        ref.setdefault(r["table_name"], {})[r["name"]] = int(r["id"])
    places = read("place.csv")
    pl_lat = np.array([float(p["lat"]) for p in places])
    pl_lon = np.array([float(p["lon"]) for p in places])
    munis = read("municipality.csv")

    out = {}
    for q in man["queries"]:
        p = query_params(man, q)
        qid = q["id"]
        info = {}
        if qid in ("q01", "q11", "q12", "q15"):
            d = hav(p["lat0"], p["lon0"], lat, lon, R)
            info["rows"] = int((d <= p["r_m"]).sum())
        elif qid in ("q02", "q13"):
            info["rows"] = p["n"]
        elif qid in ("q03", "q14"):
            m = (lat >= p["min_lat"]) & (lat <= p["max_lat"]) & (lon >= p["min_lon"]) & (lon <= p["max_lon"])
            info["rows"] = int(m.sum())
        elif qid == "q04":
            m = (typ == ref["record_type"][p["type_name"]]) & (fac == ref["faction"][p["faction_name"]])
            info["candidates"] = int(m.sum())
            info["rows"] = min(p["n"], int(m.sum()))
        elif qid == "q05":
            d = hav(p["lat0"], p["lon0"], lat, lon, R)
            m = d <= p["r_m"]
            info["rows"] = len(set(zip(fac[m].tolist(), typ[m].tolist())))
            info["records_in_radius"] = int(m.sum())
        elif qid == "q06":
            info["rows"] = len(rec)
        elif qid == "q07":
            cells = set(zip(np.floor(lat / p["grid_step"]).astype(int).tolist(),
                            np.floor(lon / p["grid_step"]).astype(int).tolist()))
            info["rows"] = len(cells)
        elif qid == "q08":
            info["rows"] = min(p["top_n"], len(set(plc.tolist())))
        elif qid == "q09":
            # geo: ячейка диаграммы Вороного = ближайший центр НП в плоскости lon/lat
            dd = (lon[:, None] - pl_lon[None, :]) ** 2 + (lat[:, None] - pl_lat[None, :]) ** 2
            nearest = dd.argmin(axis=1)
            geo_cnt = np.bincount(nearest, minlength=len(places))
            # nogeo: попадание в охватывающий прямоугольник зоны (прямоугольники пересекаются)
            nog_cnt = []
            for m_ in munis:
                mm = ((lat >= float(m_["min_lat"])) & (lat <= float(m_["max_lat"]))
                      & (lon >= float(m_["min_lon"])) & (lon <= float(m_["max_lon"])))
                nog_cnt.append(int(mm.sum()))
            info["rows"] = len(munis)
            info["geo_total"] = int(geo_cnt.sum())
            info["nogeo_total"] = int(sum(nog_cnt))
            info["geo_by_muni"] = {m_["name"]: int(c) for m_, c in zip(munis, geo_cnt)}
            info["nogeo_by_muni"] = {m_["name"]: c for m_, c in zip(munis, nog_cnt)}
            info["abs_diff_total"] = int(sum(abs(int(g) - n) for g, n in zip(geo_cnt, nog_cnt)))
        elif qid == "q10":
            d = hav(p["lat0"], p["lon0"], lat, lon, R)
            m = (d <= p["r_m"]) & (fac == ref["faction"][p["faction_name"]])
            info["candidates"] = int(m.sum())
            info["rows"] = min(p["n"], int(m.sum()))
        assert info["rows"] > 0, f"{qid}: пустой результат"
        out[qid] = info
        print(f"{qid}: ожидаемо {info['rows']} строк" + (f" (кандидатов {info['candidates']})" if "candidates" in info else ""))
    (QUERIES / "expected_rows.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    g = out["q09"]
    print(f"q09: сумма по зонам geo={g['geo_total']}, nogeo(bbox)={g['nogeo_total']}, "
          f"суммарное расхождение по зонам={g['abs_diff_total']}")


if __name__ == "__main__":
    main()
