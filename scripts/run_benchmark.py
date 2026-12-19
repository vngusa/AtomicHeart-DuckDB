#!/usr/bin/env python3
"""
Замеры производительности: каждый запрос в вариантах geo и nogeo.

Для каждой пары (запрос, вариант):
  1. EXPLAIN (без выполнения) -> results/plans/<qid>_<variant>.txt
  2. «холодный» запуск на новом соединении (кэш ОС НЕ сбрасывается)
  3. 2 прогрева и 5 замеров на одном соединении
  4. EXPLAIN ANALYZE (дописывается в тот же файл плана)
Время берётся от начала EXECUTE до получения всех строк (fetchall), разбор SQL в него не входит:
запрос заранее подготовлен командой PREPARE, параметры заданы через SET VARIABLE.

Результаты:
  results/measurements.csv  (query_id, variant, run, time_ms, rows, plan_file)
  results/summary.csv, results/index_usage.csv, results/environment.json, results/run_log.json
"""
import argparse
import csv
import json
import os
import platform
import re
import statistics
import sys
import time

import duckdb

from common import PLANS, RESULTS, QUERIES, ROOT, VARIANTS, DUCK_SETTINGS, manifest, query_file, query_params, \
    strip_sql_comments, utf8_stdout
from dbutil import connect


def total_ram_gb():
    try:
        import psutil
        return round(psutil.virtual_memory().total / 2 ** 30, 1)
    except ImportError:
        pass
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / 2 ** 30, 1)
        with open("/proc/meminfo") as f:
            return round(int(f.readline().split()[1]) / 2 ** 20, 1)
    except Exception:  # noqa: BLE001
        return None


def set_variables(con, params):
    for k, v in params.items():
        if isinstance(v, bool):
            lit = "TRUE" if v else "FALSE"
        elif isinstance(v, int):
            lit = str(v)
        elif isinstance(v, float):
            lit = f"CAST({v!r} AS DOUBLE)"
        else:
            lit = "'" + str(v).replace("'", "''") + "'"
        con.execute(f"SET VARIABLE {k} = {lit}")


def plan_text(rows):
    return "\n".join(str(r[-1]) for r in rows)


def index_usage(plan):
    low = plan.lower()
    if "rtree index scan" in low or "rtree_index_scan" in low:
        used = "R-tree (Rtree Index Scan)"
    elif "index scan" in low or "index_scan" in low:
        used = "ART-индекс (Index Scan)"
    else:
        used = "индекс не использован (Seq Scan)"
    names = sorted(set(re.findall(r"Index: *(\w+)", plan)) | set(re.findall(r"idx_[a-z_]+", plan)))
    ops = []
    for t in re.findall(r"╭─ ([A-Za-z_ ]+?) ─", plan):
        if t not in ops:
            ops.append(t)
    return used, ", ".join(names), "; ".join(ops)


def lit(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def inline_params(sql, params):
    """Подставляет значения параметров вместо getvariable('имя'), чтобы оптимизатор видел константы."""
    return re.sub(r"getvariable\('(\w+)'\)", lambda m: lit(params[m.group(1)]), sql)


def timed(con, stmt):
    t = time.perf_counter()
    rows = con.execute(stmt).fetchall()
    return (time.perf_counter() - t) * 1000.0, rows


def check_rows(qid, variant, rows, exp):
    e = exp[qid]
    info = {"rows": len(rows), "expected": e["rows"]}
    tol = max(2, int(0.002 * e["rows"]))
    info["rows_ok"] = abs(len(rows) - e["rows"]) <= tol
    if qid == "q09":
        want = e["geo_by_muni"] if variant == "geo" else e["nogeo_by_muni"]
        got = {r[0]: int(r[1]) for r in rows}
        diffs = [abs(got.get(k, -1) - v) for k, v in want.items()]
        info["counts_max_abs_diff"] = max(diffs)
        info["counts_total"] = sum(got.values())
        info["counts_ok"] = max(diffs) <= 5
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--only", help="id запросов через запятую, например q01,q03")
    args = ap.parse_args()
    utf8_stdout()

    man = manifest()
    exp = json.loads((QUERIES / "expected_rows.json").read_text(encoding="utf-8"))
    only = set(args.only.split(",")) if args.only else None
    PLANS.mkdir(parents=True, exist_ok=True)

    env = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"), "os": platform.platform(), "python": platform.python_version(),
        "cpu": platform.processor() or platform.machine(), "cpu_count": os.cpu_count(), "ram_gb": total_ram_gb(),
        "duckdb": duckdb.__version__, "duckdb_settings": DUCK_SETTINGS,
        "warmup_runs": args.warmup, "measured_runs": args.runs,
        "os_cache_dropped": False,
        "note": "Кэш ОС не сбрасывался: «холодный» запуск = новое соединение с пустым буферным пулом DuckDB.",
    }
    meas, summary, usage, log = [], [], [], {"notes": [], "queries": {}}

    for q in man["queries"]:
        if only and q["id"] not in only:
            continue
        params = query_params(man, q)
        for variant in VARIANTS:
            sql = strip_sql_comments(query_file(variant, q).read_text(encoding="utf-8"))
            sql = inline_params(sql, params)
            plan_file = PLANS / f"{q['id']}_{variant}.txt"
            rel_plan = plan_file.relative_to(ROOT).as_posix()
            print(f"{q['id']} [{variant}] {q['title']}", flush=True)

            # 1. план без выполнения
            con, notes = connect(variant)
            log["notes"] += [f"{variant}: {n}" for n in notes]
            set_variables(con, params)
            plan = plan_text(con.execute("EXPLAIN " + sql).fetchall())
            con.close()

            # 2. холодный запуск: новое соединение
            con, _ = connect(variant)
            set_variables(con, params)
            mode = "prepared"
            try:
                con.execute(f"PREPARE stmt AS {sql}")
                run_sql = "EXECUTE stmt"
            except Exception as e:  # noqa: BLE001
                mode = "direct"
                run_sql = sql
                log["notes"].append(f"{q['id']} [{variant}]: PREPARE не сработал ({str(e)[:120]}), запрос выполняется напрямую")
            ms, rows = timed(con, run_sql)
            meas.append([q["id"], variant, "cold", round(ms, 3), len(rows), rel_plan])
            info = check_rows(q["id"], variant, rows, exp)
            info["mode"] = mode
            log["queries"][f"{q['id']}_{variant}"] = info
            if not info["rows_ok"] or info.get("counts_ok") is False:
                print(f"   ВНИМАНИЕ: результат не совпал с эталоном: {info}", flush=True)

            # 3. прогрев и замеры
            for i in range(args.warmup):
                ms, rows = timed(con, run_sql)
                meas.append([q["id"], variant, f"w{i + 1}", round(ms, 3), len(rows), rel_plan])
            times = []
            for i in range(args.runs):
                ms, rows = timed(con, run_sql)
                times.append(ms)
                meas.append([q["id"], variant, i + 1, round(ms, 3), len(rows), rel_plan])

            # 4. EXPLAIN ANALYZE
            analyzed = plan_text(con.execute("EXPLAIN ANALYZE " + sql).fetchall())
            con.close()
            plan_file.write_text(
                f"Запрос {q['id']} ({variant}): {q['title']}\n"
                f"Параметры: {json.dumps(params, ensure_ascii=False)}\n\n"
                f"----- SQL -----\n{sql}\n\n----- EXPLAIN -----\n{plan}\n\n----- EXPLAIN ANALYZE -----\n{analyzed}\n",
                encoding="utf-8")
            used, names, ops = index_usage(plan)
            usage.append([q["id"], variant, used, names, ops])
            summary.append([q["id"], variant, round(min(times), 3), round(statistics.median(times), 3),
                            round(max(times), 3), len(rows), round(meas[-args.runs - args.warmup - 1][3], 3), rel_plan])
            print(f"   min/med/max = {min(times):.1f} / {statistics.median(times):.1f} / {max(times):.1f} мс, "
                  f"строк {len(rows)}, индекс: {used}", flush=True)

    def write(name, header, rows):
        with open(RESULTS / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)

    write("measurements.csv", ["query_id", "variant", "run", "time_ms", "rows", "plan_file"], meas)
    write("summary.csv", ["query_id", "variant", "min_ms", "median_ms", "max_ms", "rows", "cold_ms", "plan_file"], summary)
    write("index_usage.csv", ["query_id", "variant", "index_used", "index_names", "operators"], usage)
    (RESULTS / "environment.json").write_text(json.dumps(env, ensure_ascii=False, indent=1), encoding="utf-8")
    (RESULTS / "run_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Готово. Файлы в results/")


if __name__ == "__main__":
    main()
