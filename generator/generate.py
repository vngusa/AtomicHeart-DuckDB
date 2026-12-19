#!/usr/bin/env python3
"""
Догенерация датасета Atomic Heart (Республика Коми) до 50 000 записей.

  python generator/generate.py                       # seed 42, 50 000 записей
  python generator/generate.py --text-source gigachat # тексты через API GigaChat

Что генерируется программно (без GigaChat):
  * идентификаторы (AH-261, AH-262, ...), типы, категории, фракции, уровни опасности;
  * координаты: центр населённого пункта + нормальный сдвиг (σ = 0.03-0.08° на НП),
    обрезка по |z| <= 3 и по границам bounds;
  * количество записей по населённым пунктам.
Что генерирует GigaChat: названия, описания, категории, способности, подфракции.

Исходные 260 записей переносятся без изменений, с исходными ID.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter, OrderedDict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text_pools as tp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

SEED = 42
TOTAL = 50_000
MIN_PER_PLACE = 100
# Охватывающий прямоугольник Республики Коми (в CSV нет блока метаданных с bounds,
# поэтому границы заданы здесь и записываются в data/meta.json)
BOUNDS = {"min_lat": 59.20, "max_lat": 68.50, "min_lon": 45.40, "max_lon": 66.50}
SIGMA_RANGE = (0.03, 0.08)
MAX_Z = 3.0

# условный вес населённого пункта (грубо по численности), нужен только для распределения
PLACE_WEIGHTS = OrderedDict([
    ("Сыктывкар", 12), ("Ухта", 8), ("Воркута", 7), ("Инта", 5), ("Печора", 5), ("Усинск", 5),
    ("Сосногорск", 4), ("Емва", 3), ("Вуктыл", 3), ("Микунь", 3), ("Ижма", 2.5), ("Усть-Кулом", 2.5),
    ("Объячево", 2.5), ("Корткерос", 2), ("Визинга", 2), ("Усть-Цильма", 2), ("Троицко-Печорск", 2),
    ("Айкино", 2), ("Койгородок", 1.5), ("Усть-Вымь", 1.5), ("Благоево", 1.5), ("Ветью", 1),
    ("Сторожевск", 1), ("Усогорск", 1), ("Кослан", 1), ("Летка", 1),
])
TYPE_ORDER = ["персонаж", "робот", "существо", "оружие", "артефакт", "локация", "организация"]
TYPE_WEIGHTS = {"робот": 0.62, "персонаж": 0.10, "существо": 0.09, "оружие": 0.07,
                "артефакт": 0.05, "локация": 0.05, "организация": 0.02}
NO_MARK_TYPES = {"персонаж"}
APPEARANCES = ["Atomic Heart (2023)", "Atomic Heart: DLC «Trapped in Limbo»",
               "Atomic Heart: DLC «Annihilation Instinct»", "Atomic Heart: DLC «Enchantment Under the Sea»"]
APPEARANCE_WEIGHTS = [0.70, 0.10, 0.10, 0.10]
FACTION_PARENTS = {"Отряд «Аргентум»": "Предприятие 3826"}


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------------------
# исходный файл
# ---------------------------------------------------------------------------
def parse_source(path):
    """В исходном CSV поле abilities содержит неэкранированные запятые, поэтому
    после csv.reader лишние поля склеиваем обратно (последние три колонки фиксированы)."""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        hdr = next(rd)
        for r in rd:
            if len(r) < 14:
                raise ValueError(f"Строка {r[:1]} содержит {len(r)} полей, ожидалось не менее 14")
            d = dict(zip(hdr[:10], r[:10]))
            d["abilities"] = ", ".join(x.strip() for x in r[10:-3])
            d["image_url"], d["danger_level"], d["first_appearance"] = r[-3:]
            d["lat"], d["lon"] = float(d["lat"]), float(d["lon"])
            d["danger_level"] = int(d["danger_level"])
            rows.append(d)
    return rows


def norm_ability(a):
    a = " ".join(a.split())
    return a[:1].upper() + a[1:] if a else a


class Dict:
    """Справочник с автоматической выдачей id (1, 2, 3, ...). Сравнение без учёта регистра."""

    def __init__(self):
        self.items = []
        self.idx = {}

    def add(self, name, **extra):
        k = name.lower()
        if k not in self.idx:
            self.items.append({"id": len(self.items) + 1, "name": name, **extra})
            self.idx[k] = len(self.items)
        return self.idx[k]

    def get(self, name):
        return self.idx[name.lower()]

    def __len__(self):
        return len(self.items)


# ---------------------------------------------------------------------------
# тексты
# ---------------------------------------------------------------------------
def get_pool(args, rng_text):
    pool_path = Path(args.pool)
    offline = tp.build_pool_offline(rng_text)

    def from_file():
        return json.loads(pool_path.read_text(encoding="utf-8"))

    mode = args.text_source
    have_creds = bool(os.environ.get("GIGACHAT_CREDENTIALS")) or (ROOT / ".env").exists()
    if mode == "auto":
        if pool_path.exists() and from_file()["meta"].get("source") == "gigachat":
            mode = "cache"
        elif have_creds:
            mode = "gigachat"
        else:
            mode = "offline"
    if mode == "cache":
        if not pool_path.exists():
            raise SystemExit(f"Нет файла {pool_path}")
        pool = from_file()
        log(f"Пул текстов взят из {pool_path} (источник: {pool['meta'].get('source')})")
        return pool
    if mode == "gigachat":
        from gigaChat_client import GigaChatClient
        log("Запрашиваю тексты у GigaChat...")
        client = GigaChatClient()
        pool = tp.build_pool_gigachat(client, log=log)
        notes = tp.top_up(pool, offline, log=log)
        pool["meta"] = {"source": "gigachat", "model": client.model, "topped_up": notes,
                        "usage": client.usage, "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    else:
        log("ВНИМАНИЕ: тексты берутся из офлайн-шаблонов, GigaChat не используется.")
        pool = offline
        pool["meta"] = {"source": "offline", "model": None, "topped_up": [], "usage": {},
                        "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    pool_path.parent.mkdir(parents=True, exist_ok=True)
    pool_path.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
    return pool


# ---------------------------------------------------------------------------
# геометрия
# ---------------------------------------------------------------------------
def allocate(total, weights, minimum):
    names = list(weights)
    w = np.array([weights[n] for n in names], float)
    rest = total - minimum * len(names)
    raw = rest * w / w.sum()
    cnt = np.floor(raw).astype(int)
    rem = rest - cnt.sum()
    for i in np.argsort(-(raw - cnt))[:rem]:
        cnt[i] += 1
    return {n: int(minimum + c) for n, c in zip(names, cnt)}


def sample_offsets(n, sigma, lat0, lon0, rng):
    """Нормальный сдвиг от центра НП. Точки с |z|>3 и вне bounds перегенерируются."""
    out = np.empty((n, 2))
    todo = np.arange(n)
    while len(todo):
        z = rng.normal(0.0, 1.0, size=(len(todo), 2))
        lat = lat0 + z[:, 0] * sigma
        lon = lon0 + z[:, 1] * sigma
        ok = ((np.abs(z) <= MAX_Z).all(axis=1)
              & (lat >= BOUNDS["min_lat"]) & (lat <= BOUNDS["max_lat"])
              & (lon >= BOUNDS["min_lon"]) & (lon <= BOUNDS["max_lon"]))
        out[todo[ok]] = np.column_stack([lat[ok], lon[ok]])
        todo = todo[~ok]
    return np.round(out, 6)


def clip_halfplane(poly, a, b, c):
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def voronoi_cells(sites):
    """Ячейки диаграммы Вороного (в плоскости lon/lat), обрезанные по bounds.
    Используются как приближение границ муниципалитетов."""
    rect = [(BOUNDS["min_lon"], BOUNDS["min_lat"]), (BOUNDS["max_lon"], BOUNDS["min_lat"]),
            (BOUNDS["max_lon"], BOUNDS["max_lat"]), (BOUNDS["min_lon"], BOUNDS["max_lat"])]
    cells = []
    for i, (xi, yi) in enumerate(sites):
        poly = list(rect)
        for j, (xj, yj) in enumerate(sites):
            if i != j:
                poly = clip_halfplane(poly, 2 * (xj - xi), 2 * (yj - yi), xj * xj + yj * yj - xi * xi - yi * yi)
        cells.append(poly)
    return cells


# ---------------------------------------------------------------------------
# основная сборка
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(ROOT / "data/source/atomic.csv"))
    ap.add_argument("--out", default=str(ROOT / "data"))
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--total", type=int, default=TOTAL)
    ap.add_argument("--text-source", choices=["auto", "gigachat", "offline", "cache"], default="auto")
    ap.add_argument("--pool", default=str(ROOT / "data/text_pool.json"))
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ss = np.random.SeedSequence(args.seed)
    s_place, s_coord, s_attr, s_text = ss.spawn(4)
    rng_place = np.random.default_rng(s_place)    # σ по населённым пунктам
    rng_coord = np.random.default_rng(s_coord)    # координаты
    rng_attr = np.random.default_rng(s_attr)      # типы, прототипы, фракции...
    rng_text = random.Random(args.seed)           # выбор текстов

    src = parse_source(args.source)
    log(f"Исходных записей: {len(src)}")

    # --- справочники из исходных данных -------------------------------------
    types = Dict()
    for t in TYPE_ORDER:
        types.add(t)
    for r in src:
        types.add(r["type"])
    cats, facs, apps, abil = Dict(), Dict(), Dict(), Dict()
    for r in src:
        cats.add(r["category"])
        facs.add(r["faction"])
    for a in APPEARANCES:
        apps.add(a)
    for r in src:
        apps.add(r["first_appearance"])
        for a in r["abilities"].split(","):
            if a.strip():
                abil.add(norm_ability(a))
    # родитель фракции
    for f in facs.items:
        f["parent_id"] = None
    for child, parent in FACTION_PARENTS.items():
        facs.items[facs.get(child) - 1]["parent_id"] = facs.get(parent)

    images = []
    for i, r in enumerate(src, 1):
        images.append({"id": i, "filename": r["image_url"].rsplit("/", 1)[-1], "source_url": r["image_url"]})
    img_of = {r["id"]: i for i, r in enumerate(src, 1)}

    places = Dict()
    by_place = {}
    for r in src:
        by_place.setdefault(r["place"], []).append(r)
    if set(by_place) != set(PLACE_WEIGHTS):
        raise SystemExit("Список населённых пунктов в данных не совпадает с PLACE_WEIGHTS")
    for name in sorted(by_place, key=lambda n: min(int(r["id"].split("-")[1]) for r in by_place[n])):
        rs = by_place[name]
        places.add(name, lat=round(sum(x["lat"] for x in rs) / len(rs), 6),
                   lon=round(sum(x["lon"] for x in rs) / len(rs), 6))
    log(f"Населённых пунктов: {len(places)}")

    # --- тексты ----------------------------------------------------------------
    pool = get_pool(args, rng_text)
    for t in TYPE_ORDER:
        for c in pool["categories"].get(t, []):
            cats.add(c)
    for a in pool["abilities"]:
        abil.add(norm_ability(a))
    new_factions = []
    for f in pool["factions"]:
        if f["name"].lower() in facs.idx:
            continue
        fid = facs.add(f["name"], parent_id=facs.get(f["parent"]))
        new_factions.append(fid)
    cats_by_type = {t: [] for t in TYPE_ORDER}
    for r in src:
        cid = cats.get(r["category"])
        if cid not in cats_by_type[r["type"]]:
            cats_by_type[r["type"]].append(cid)
    for t in TYPE_ORDER:
        for c in pool["categories"].get(t, []):
            cid = cats.get(c)
            if cid not in cats_by_type[t]:
                cats_by_type[t].append(cid)

    # --- распределение по населённым пунктам -------------------------------------
    target = allocate(args.total, PLACE_WEIGHTS, MIN_PER_PLACE)
    orig_cnt = Counter(r["place"] for r in src)
    need = {p: target[p] - orig_cnt[p] for p in target}
    assert all(v >= 0 for v in need.values())
    n_new = sum(need.values())
    assert n_new + len(src) == args.total

    sigma = {p: round(float(rng_place.uniform(*SIGMA_RANGE)), 4) for p in PLACE_WEIGHTS}
    coords = {}
    for p in PLACE_WEIGHTS:           # порядок фиксирован => воспроизводимость
        pl = places.items[places.get(p) - 1]
        coords[p] = sample_offsets(need[p], sigma[p], pl["lat"], pl["lon"], rng_coord)
    slots = [p for p in PLACE_WEIGHTS for _ in range(need[p])]
    rng_attr.shuffle(slots)           # id не группируются по населённым пунктам
    ptr = Counter()

    # --- новые записи ---------------------------------------------------------------
    protos = {t: [r for r in src if r["type"] == t] for t in TYPE_ORDER}
    tw = np.array([TYPE_WEIGHTS[t] for t in TYPE_ORDER])
    tw = tw / tw.sum()
    all_abil_ids = list(range(1, len(abil) + 1))

    records, rec_abil = [], []
    for r in src:
        records.append({
            "id": r["id"], "type_id": types.get(r["type"]), "place_id": places.get(r["place"]),
            "faction_id": facs.get(r["faction"]), "category_id": cats.get(r["category"]),
            "appearance_id": apps.get(r["first_appearance"]), "image_id": img_of[r["id"]],
            "name": r["name"], "name_orig": r["name_orig"], "description": r["description"],
            "danger": r["danger_level"], "lat": r["lat"], "lon": r["lon"],
        })
        for a in dict.fromkeys(norm_ability(x) for x in r["abilities"].split(",") if x.strip()):
            rec_abil.append((r["id"], abil.get(a)))

    names_pool = pool["names"]
    descr_pool = pool["descriptions"]
    for k, place in enumerate(slots):
        n = len(src) + k + 1
        rid = f"AH-{n:03d}"
        t = TYPE_ORDER[int(rng_attr.choice(len(TYPE_ORDER), p=tw))]
        proto = protos[t][int(rng_attr.integers(len(protos[t])))]

        base = names_pool[t][int(rng_attr.integers(len(names_pool[t])))]
        if t in NO_MARK_TYPES:
            name, name_orig = base["ru"], base["orig"]
        else:
            lr, lo = tp.MARK_LETTERS[int(rng_attr.integers(len(tp.MARK_LETTERS)))]
            num = int(rng_attr.integers(1, 100))
            name, name_orig = f"{base['ru']} {lr}-{num}", f"{base['orig']} {lo}-{num}"
        desc = descr_pool[t][int(rng_attr.integers(len(descr_pool[t])))]
        desc = f"{desc.rstrip()} Район: {place}."

        cat_id = cats.get(proto["category"]) if rng_attr.random() < 0.6 else \
            cats_by_type[t][int(rng_attr.integers(len(cats_by_type[t])))]
        fac_id = facs.get(proto["faction"]) if (rng_attr.random() < 0.8 or not new_factions) else \
            new_factions[int(rng_attr.integers(len(new_factions)))]
        danger = int(min(5, max(1, proto["danger_level"] + int(rng_attr.integers(-1, 2)))))
        app_id = int(rng_attr.choice(len(APPEARANCES), p=APPEARANCE_WEIGHTS)) + 1
        app_id = apps.get(APPEARANCES[app_id - 1])

        ab = list(dict.fromkeys(abil.get(norm_ability(x)) for x in proto["abilities"].split(",") if x.strip()))
        if len(ab) < 3 and rng_attr.random() < 0.4:
            extra = int(rng_attr.choice(all_abil_ids))
            if extra not in ab:
                ab.append(extra)
        if not ab:
            ab = [int(rng_attr.choice(all_abil_ids))]

        i = ptr[place]
        ptr[place] += 1
        lat, lon = coords[place][i]
        records.append({
            "id": rid, "type_id": types.get(t), "place_id": places.get(place), "faction_id": fac_id,
            "category_id": cat_id, "appearance_id": app_id, "image_id": img_of[proto["id"]],
            "name": name, "name_orig": name_orig, "description": desc, "danger": danger,
            "lat": float(lat), "lon": float(lon),
        })
        for a in ab:
            rec_abil.append((rid, a))

    # --- муниципальные зоны --------------------------------------------------------------
    sites = [(p["lon"], p["lat"]) for p in places.items]
    cells = voronoi_cells(sites)
    munis = []
    for p, poly in zip(places.items, cells):
        xs, ys = [c[0] for c in poly], [c[1] for c in poly]
        ring = poly + [poly[0]]
        wkt = "POLYGON((" + ", ".join(f"{x:.6f} {y:.6f}" for x, y in ring) + "))"
        munis.append({"id": p["id"], "name": f"{p['name']} (зона)", "place_id": p["id"],
                      "min_lat": round(min(ys), 6), "max_lat": round(max(ys), 6),
                      "min_lon": round(min(xs), 6), "max_lon": round(max(xs), 6), "wkt": wkt})

    # --- запись файлов ---------------------------------------------------------------------
    def write(name, header, rows):
        with open(out / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)

    rec_cols = ["id", "type_id", "place_id", "faction_id", "category_id", "appearance_id", "image_id",
                "name", "name_orig", "description", "danger", "lat", "lon"]
    write("records.csv", rec_cols, [[r[c] for c in rec_cols] for r in records])
    write("record_ability.csv", ["record_id", "ability_id"], rec_abil)
    write("place.csv", ["id", "name", "lat", "lon"], [[p["id"], p["name"], p["lat"], p["lon"]] for p in places.items])
    write("image.csv", ["id", "filename", "source_url"], [[i["id"], i["filename"], i["source_url"]] for i in images])
    write("municipality.csv", ["id", "name", "place_id", "min_lat", "max_lat", "min_lon", "max_lon", "wkt"],
          [[m[c] for c in ("id", "name", "place_id", "min_lat", "max_lat", "min_lon", "max_lon", "wkt")] for m in munis])
    ref = []
    for tname, d in (("record_type", types), ("category", cats), ("faction", facs),
                     ("appearance", apps), ("ability", abil)):
        for it in d.items:
            ref.append([tname, it["id"], it["name"], it.get("parent_id") or ""])
    write("reference.csv", ["table_name", "id", "name", "parent_id"], ref)

    sha = hashlib.sha256((out / "records.csv").read_bytes()).hexdigest()
    meta = {
        "seed": args.seed, "total": len(records), "original": len(src), "generated": n_new,
        "bounds": BOUNDS, "sigma_range_deg": SIGMA_RANGE, "sigma_by_place": sigma, "max_z": MAX_Z,
        "min_per_place": MIN_PER_PLACE, "per_place": {p: int(target[p]) for p in target},
        "type_weights": TYPE_WEIGHTS, "text_source": pool["meta"]["source"], "text_model": pool["meta"].get("model"),
        "text_topped_up": pool["meta"].get("topped_up", []), "gigachat_usage": pool["meta"].get("usage", {}),
        "dict_sizes": {"record_type": len(types), "category": len(cats), "faction": len(facs),
                       "appearance": len(apps), "ability": len(abil), "place": len(places),
                       "image": len(images), "municipality": len(munis)},
        "record_ability_rows": len(rec_abil), "records_csv_sha256": sha,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Готово: {len(records)} записей, {len(rec_abil)} связей запись-способность, sha256={sha[:12]}...")


if __name__ == "__main__":
    main()
