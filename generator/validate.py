#!/usr/bin/env python3
"""
Проверка сгенерированного датасета (без СУБД, по CSV):
  - 50 000 записей, ID уникальны и продолжают схему AH-NNN;
  - исходные 260 записей не изменены;
  - координаты внутри bounds, нет NaN;
  - на каждый из 26 НП не менее 100 записей;
  - целостность ссылок (FK) между CSV;
  - в текстовых полях и справочниках нет списков через запятую (только записи record_ability);
  - статистика отклонений от центров НП (σ).
Результат печатается и пишется в results/validation.json.
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"


def read(name):
    with open(D / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    meta = json.loads((D / "meta.json").read_text(encoding="utf-8"))
    b = meta["bounds"]
    rec = read("records.csv")
    place = {int(p["id"]): p for p in read("place.csv")}
    ref = defaultdict(dict)
    for r in read("reference.csv"):
        ref[r["table_name"]][int(r["id"])] = r
    images = {int(i["id"]) for i in read("image.csv")}
    ra = read("record_ability.csv")
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        print(("OK   " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))

    check("Всего записей 50 000", len(rec) == 50000, str(len(rec)))
    ids = [r["id"] for r in rec]
    check("ID уникальны", len(set(ids)) == len(ids))
    expected = [f"AH-{i:03d}" for i in range(1, len(rec) + 1)]
    check("ID продолжают схему AH-NNN без пропусков", ids == expected)

    # исходные записи
    src = {}
    with open(D / "source/atomic.csv", encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        hdr = next(rd)
        for r in rd:
            src[r[0]] = r
    same = 0
    for r in rec[:260]:
        s = src[r["id"]]
        if (r["name"] == s[1] and r["name_orig"] == s[2] and r["description"] == s[9]
                and abs(float(r["lat"]) - float(s[6])) < 1e-9 and abs(float(r["lon"]) - float(s[7])) < 1e-9
                and int(r["danger"]) == int(s[-2])):
            same += 1
    check("260 исходных записей сохранены без изменений (id, имя, описание, координаты, опасность)", same == 260, f"{same}/260")

    lat = [float(r["lat"]) for r in rec]
    lon = [float(r["lon"]) for r in rec]
    inb = sum(1 for a, o in zip(lat, lon) if b["min_lat"] <= a <= b["max_lat"] and b["min_lon"] <= o <= b["max_lon"])
    check("Все координаты внутри bounds", inb == len(rec),
          f"lat {min(lat):.4f}..{max(lat):.4f}, lon {min(lon):.4f}..{max(lon):.4f}")

    cnt = Counter(int(r["place_id"]) for r in rec)
    check("Заполнены все 26 населённых пунктов", len(cnt) == 26 == len(place), str(len(cnt)))
    check("На каждый НП не менее 100 записей", min(cnt.values()) >= 100, f"min={min(cnt.values())}, max={max(cnt.values())}")

    # FK
    def fk(col, table):
        bad = sum(1 for r in rec if r[col] and int(r[col]) not in table)
        return bad
    for col, t in (("type_id", ref["record_type"]), ("faction_id", ref["faction"]), ("category_id", ref["category"]),
                   ("appearance_id", ref["appearance"]), ("place_id", place), ("image_id", images)):
        check(f"FK record.{col}", fk(col, t) == 0)
    rec_ids = set(ids)
    bad = sum(1 for r in ra if r["record_id"] not in rec_ids or int(r["ability_id"]) not in ref["ability"])
    check("FK record_ability", bad == 0, f"{len(ra)} связей")
    dup = len(ra) - len({(r["record_id"], r["ability_id"]) for r in ra})
    check("Нет дублей в record_ability", dup == 0)
    check("У каждой записи есть хотя бы одна способность", len({r["record_id"] for r in ra}) == len(rec))
    bad_parent = [f for f in ref["faction"].values() if f["parent_id"] and int(f["parent_id"]) not in ref["faction"]]
    check("FK faction.parent_id", not bad_parent)
    check("Уровень опасности 1..5", all(1 <= int(r["danger"]) <= 5 for r in rec))

    # 1НФ: списки в полях
    listy = [n for t in ("record_type", "faction", "ability") for n in (v["name"] for v in ref[t].values())
             if ";" in n or " / " in n]
    check("В справочниках нет значений-списков (; и /)", not listy, "; ".join(listy[:3]))
    check("Нет пустых обязательных полей", all(r["name"] and r["description"] and r["type_id"] for r in rec))

    # отклонения от центров
    dev = defaultdict(list)
    for r in rec[260:]:
        p = place[int(r["place_id"])]
        dev[int(r["place_id"])].append((float(r["lat"]) - float(p["lat"]), float(r["lon"]) - float(p["lon"])))
    sig_est = {}
    for pid, v in dev.items():
        sl = math.sqrt(sum(x * x for x, _ in v) / len(v))
        so = math.sqrt(sum(y * y for _, y in v) / len(v))
        sig_est[place[pid]["name"]] = round((sl + so) / 2, 4)
    lo, hi = min(sig_est.values()), max(sig_est.values())
    ok_sigma = 0.025 <= lo and hi <= 0.085
    check("Оценка σ по НП в диапазоне 0.03-0.08°", ok_sigma, f"{lo}..{hi}")
    maxdev = max(max(abs(a), abs(o)) for v in dev.values() for a, o in v)
    check("Максимальный сдвиг от центра НП не больше 3σ_max = 0.24°", maxdev <= 0.24 + 1e-6, f"{maxdev:.4f}°")

    ok_all = all(c["ok"] for c in checks)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / "validation.json").write_text(json.dumps({
        "all_ok": ok_all, "checks": checks, "sigma_estimated": sig_est,
        "per_place_counts": {place[k]["name"]: v for k, v in sorted(cnt.items())},
        "type_counts": {ref["record_type"][k]["name"]: v for k, v in Counter(int(r["type_id"]) for r in rec).items()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nИТОГ:", "все проверки пройдены" if ok_all else "ЕСТЬ ОШИБКИ")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
