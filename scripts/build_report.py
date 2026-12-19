#!/usr/bin/env python3
import csv
import json
import statistics
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle, KeepTogether)

from common import DATA, DDL, PLANS, QUERIES, RESULTS, ROOT, manifest, utf8_stdout

FONT_SETS = [
    ("C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/timesi.ttf", "C:/Windows/Fonts/cour.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
     "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
     "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
     "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
]


def register_fonts():
    for reg, bold, ital, mono in FONT_SETS:
        if all(Path(p).exists() for p in (reg, bold, ital, mono)):
            pdfmetrics.registerFont(TTFont("T", reg))
            pdfmetrics.registerFont(TTFont("T-B", bold))
            pdfmetrics.registerFont(TTFont("T-I", ital))
            pdfmetrics.registerFont(TTFont("M", mono))
            pdfmetrics.registerFontFamily("T", normal="T", bold="T-B", italic="T-I", boldItalic="T-B")
            return
    sys.exit("Не найдены шрифты с кириллицей (Times New Roman / Liberation / DejaVu)")


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cload(p):
    p = Path(p)
    if not p.exists():
        return None
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(x, d=1):
    return f"{x:,.{d}f}".replace(",", "\u00a0").replace(".", ",")


def main():
    utf8_stdout()
    register_fonts()
    meta = jload(DATA / "meta.json")
    load = jload(RESULTS / "load_stats.json")
    env = jload(RESULTS / "environment.json")
    runlog = jload(RESULTS / "run_log.json")
    valid = jload(RESULTS / "validation.json")
    summary = cload(RESULTS / "summary.csv")
    usage = cload(RESULTS / "index_usage.csv")
    man = manifest()
    exp = jload(QUERIES / "expected_rows.json")
    have = bool(summary and load)

    base = ParagraphStyle("b", fontName="T", fontSize=13, leading=19, alignment=TA_JUSTIFY, firstLineIndent=1.25 * cm)
    plain = ParagraphStyle("p", parent=base, firstLineIndent=0)
    h1 = ParagraphStyle("h1", fontName="T-B", fontSize=15, leading=20, spaceBefore=14, spaceAfter=8)
    h2 = ParagraphStyle("h2", fontName="T-B", fontSize=13, leading=18, spaceBefore=8, spaceAfter=4)
    center = ParagraphStyle("c", parent=plain, alignment=TA_CENTER)
    small = ParagraphStyle("s", fontName="T", fontSize=10.5, leading=13)
    smallc = ParagraphStyle("sc", parent=small, alignment=TA_CENTER)
    cap = ParagraphStyle("cap", fontName="T-I", fontSize=11, leading=14, alignment=TA_CENTER, spaceAfter=8, spaceBefore=3)
    code = ParagraphStyle("code", fontName="M", fontSize=7.6, leading=9.2)
    todo = ParagraphStyle("todo", parent=plain, textColor=colors.HexColor("#9a1c1c"))

    S = []
    P = lambda t, st=base: S.append(Paragraph(t, st))

    # ---------------- титульный лист ----------------
    for t in ("Министерство образования и науки Республики Коми",
              "Государственное автономное профессиональное образовательное учреждение",
              "«Сыктывкарский торгово-экономический колледж»",
              "(ГАПОУ «СТЭК»)"):
        S.append(Paragraph(t, center))
    S.append(Spacer(1, 4.5 * cm))
    S.append(Paragraph("<b>ОТЧЁТ</b>", ParagraphStyle("t1", parent=center, fontSize=18, leading=24)))
    S.append(Paragraph("по практическому заданию", center))
    S.append(Spacer(1, 0.4 * cm))
    S.append(Paragraph("«Расширение (догенерация) датасета до 50&nbsp;000 записей, приведение к 3НФ и сравнительный анализ "
                       "геопространственных и обычных запросов»", ParagraphStyle("t2", parent=center, fontSize=14, leading=20)))
    S.append(Spacer(1, 0.8 * cm))
    S.append(Paragraph("Датасет: Atomic Heart<br/>СУБД: DuckDB + Spatial extension", center))
    S.append(Spacer(1, 4.5 * cm))
    sig = ParagraphStyle("sig", parent=plain, alignment=0, leftIndent=8.5 * cm)
    S.append(Paragraph("Выполнил: студент группы ИС-41<br/>Глушко Иван Олегович", sig))
    S.append(Spacer(1, 0.5 * cm))
    S.append(Paragraph("Проверил: преподаватель<br/>Кирпичев Алексей Николаевич", sig))
    S.append(Spacer(1, 3.0 * cm))
    S.append(Paragraph("Сыктывкар, 2026", center))
    S.append(PageBreak())

    # ---------------- 1 ----------------
    S.append(Paragraph("1. Исходный датасет и СУБД", h1))
    P(f"Выдан датасет <b>Atomic Heart</b> (альтернативный СССР, формат CSV): {meta['original']} исходных записей, "
      "привязанных к 26 населённым пунктам Республики Коми. У каждой записи есть идентификатор вида AH-001, название "
      "и оригинальное название, тип (робот, персонаж, существо, оружие, артефакт, локация, организация), категория, "
      "фракция, координаты, населённый пункт, описание, способности, ссылка на изображение, уровень опасности "
      "(от 1 до 5) и первое появление. Большинство записей (202 из 260) относится к типу «робот».")
    P("В исходном файле нет блока метаданных с границами bounds, поэтому в качестве bounds использован охватывающий "
      f"прямоугольник республики: широта {meta['bounds']['min_lat']}–{meta['bounds']['max_lat']}, долгота "
      f"{meta['bounds']['min_lon']}–{meta['bounds']['max_lon']}. Все исходные точки лежат внутри него "
      "(широта 59,60–67,51, долгота 47,96–64,05). Поле abilities в исходном файле содержит неэкранированные запятые, "
      "поэтому разбор выполняется с учётом того, что три последние колонки фиксированы.")
    ver = (env or {}).get("duckdb", "см. README")
    ext = ((load or {}).get("geo") or {}).get("spatial_extension_version", "—")
    P(f"Выдана СУБД <b>DuckDB</b> с расширением <b>spatial</b> (версия DuckDB: {esc(ver)}, расширения spatial: {esc(ext)}). "
      "DuckDB встраиваемая колоночная СУБД, ориентированная на аналитические запросы. Расширение добавляет тип "
      "GEOMETRY, функции ST_* и R-tree-индексы (CREATE INDEX ... USING RTREE). База хранится в одном файле.")

    # ---------------- 2 ----------------
    S.append(Paragraph("2. Схема базы данных в 3НФ", h1))
    P("Схема построена так, чтобы в таблицах не было повторяющихся групп и списков, а неключевые поля зависели только от "
      "первичного ключа. Тип, категория, фракция, «первое появление» и способности вынесены в справочники. Иерархия "
      "фракций задаётся полем faction.parent_id. Список способностей из исходного поля abilities нормализован в связь "
      "многие-ко-многим record_ability. Для муниципальных зон используется отдельная таблица municipality. "
      "Таблицы race, rank и equipment из примерного набора в задании в датасете Atomic Heart не нужны: рас и званий "
      "в данных нет, а роль «снаряжения» играют способности (ability).")
    img = RESULTS / "er_diagram.png"
    if img.exists():
        S.append(Image(str(img), width=17 * cm, height=17 * cm * 0.64))
        S.append(Paragraph("Рисунок 1. ER-диаграмма (3НФ)", cap))
    rows = [["Таблица", "Назначение", "Строк"]]
    desc = {"record": "основная таблица записей", "record_type": "справочник типов", "category": "справочник категорий",
            "faction": "фракции и подфракции (parent_id)", "appearance": "справочник «первое появление»",
            "ability": "справочник способностей", "record_ability": "связь запись – способность (M:N)",
            "place": "населённые пункты", "image": "изображения", "municipality": "условные муниципальные зоны"}
    sizes = meta["dict_sizes"]
    cnt = {"record": meta["total"], "record_ability": meta["record_ability_rows"], "record_type": sizes["record_type"],
           "category": sizes["category"], "faction": sizes["faction"], "appearance": sizes["appearance"],
           "ability": sizes["ability"], "place": sizes["place"], "image": sizes["image"], "municipality": sizes["municipality"]}
    for k in desc:
        rows.append([k, desc[k], fmt(cnt[k], 0)])
    tb = Table(rows, colWidths=[3.8 * cm, 9.2 * cm, 2.6 * cm], repeatRows=1)
    tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "T", 11), ("FONT", (0, 0), (-1, 0), "T-B", 11),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6"))]))
    S.append(Spacer(1, 4))
    S.append(tb)
    S.append(Paragraph("Таблица 1. Состав базы данных", cap))
    P("Ограничения: первичные и внешние ключи, NOT NULL для обязательных полей, CHECK на координаты (широта и долгота "
      "в пределах bounds) и на уровень опасности (1–5), UNIQUE на названия справочников. Названия фракции, типа и "
      "категории хранятся один раз в справочнике, поэтому транзитивных зависимостей нет.")

    # ---------------- 3 ----------------
    S.append(Paragraph("3. Генерация датасета", h1))
    ts = meta["text_source"]
    P(f"Скрипт generator/generate.py полностью воспроизводим: seed = <b>{meta['seed']}</b>, повторный запуск даёт "
      f"тот же records.csv (контрольная сумма SHA-256: {meta['records_csv_sha256'][:16]}…). Исходные {meta['original']} записей "
      f"сохранены без изменений и с исходными ID, новые ID продолжают нумерацию (AH-261 … AH-50000). Сгенерировано "
      f"{fmt(meta['generated'], 0)} записей, итого {fmt(meta['total'], 0)}.")
    P("<b>Координаты</b> генерируются только программно: центр населённого пункта (среднее по его исходным записям) "
      "плюс нормальный сдвиг по широте и долготе. Среднеквадратичное отклонение σ выбирается для каждого населённого "
      "пункта случайно из диапазона 0,03–0,08°. Сдвиги больше 3σ и точки вне bounds отбрасываются и генерируются заново. "
      "Количество записей по населённым пунктам пропорционально условному весу пункта, но не меньше "
      f"{meta['min_per_place']} на пункт. Распределение по пунктам приведено в таблице 2.")
    pp = meta["per_place"]
    names = list(pp)
    half = (len(names) + 1) // 2
    rows = [["Населённый пункт", "Записей", "Населённый пункт", "Записей"]]
    for i in range(half):
        a = names[i]
        b = names[i + half] if i + half < len(names) else ""
        rows.append([a, fmt(pp[a], 0), b, fmt(pp[b], 0) if b else ""])
    tb = Table(rows, colWidths=[4.6 * cm, 2.6 * cm, 4.6 * cm, 2.6 * cm], repeatRows=1)
    tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "T", 10.5), ("FONT", (0, 0), (-1, 0), "T-B", 10.5),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                            ("ALIGN", (3, 1), (3, -1), "RIGHT"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6"))]))
    S.append(Spacer(1, 4))
    S.append(tb)
    S.append(Paragraph("Таблица 2. Число записей по населённым пунктам", cap))
    if ts == "gigachat":
        u = meta.get("gigachat_usage") or {}
        P(f"<b>GigaChat</b> (модель {esc(meta.get('text_model'))}) использовался для текстовых полей: названия и оригинальные "
          "названия, описания, категории, способности и подфракции. Модель вызывается пакетами, из ответов собираются "
          "пулы уникальных значений (data/text_pool.json), а скрипт комбинирует их с программно сгенерированными "
          f"атрибутами. Всего запросов к API: {u.get('requests', '—')}, токенов: {u.get('total_tokens', '—')}. "
          "Ключ авторизации в репозиторий не попадает (переменная окружения или файл .env, который указан в .gitignore).")
        if meta.get("text_topped_up"):
            P("Если модель вернула слишком мало уникальных значений, пул дополнялся из офлайн-шаблонов: "
              + esc("; ".join(meta["text_topped_up"])) + ".")
    else:
        S.append(Paragraph("ВНИМАНИЕ: данные в этой сборке созданы с офлайн-шаблонами вместо GigaChat (нет ключа). "
                           "Перед сдачей нужно запустить генерацию с ключом GigaChat и пересобрать отчёт.", todo))
    P("Остальные атрибуты новой записи (тип, категория, фракция, способности, уровень опасности, изображение) "
      "наследуются от случайно выбранной исходной записи того же типа с небольшими случайными вариациями, "
      "поэтому распределения остаются похожими на исходные. Многозначные поля (способности) записываются в отдельную "
      f"таблицу связей: {fmt(meta['record_ability_rows'], 0)} строк.")
    if valid:
        ok = sum(c["ok"] for c in valid["checks"])
        P(f"Скрипт generator/validate.py проверяет итоговые CSV. Пройдено проверок: {ok} из {len(valid['checks'])} "
          "(объём 50 000, уникальность и непрерывность ID, неизменность исходных записей, координаты в bounds, "
          "не менее 100 записей на каждый из 26 пунктов, целостность внешних ключей, отсутствие списков в полях, "
          "оценка σ по пунктам). Результат сохранён в results/validation.json.")

    # ---------------- 4 ----------------
    S.append(Paragraph("4. DDL и индексы", h1))
    P("Полные скрипты находятся в ddl/geo_schema.sql и ddl/nogeo_schema.sql. Ниже приведены основные отличия двух вариантов.")
    geo_snip = ("-- dataset_geo\nINSTALL spatial;\nLOAD spatial;\n\nCREATE TABLE record (\n    id VARCHAR PRIMARY KEY,\n    ...\n"
                "    lat DOUBLE NOT NULL CHECK (lat BETWEEN 59.20 AND 68.50),\n    lon DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50),\n"
                "    geom GEOMETRY NOT NULL\n);\n\nCREATE INDEX idx_record_geom ON record USING RTREE (geom);\n"
                "CREATE INDEX idx_place_geom ON place USING RTREE (geom);\nCREATE INDEX idx_municipality_geom ON municipality USING RTREE (geom);\n"
                "CREATE INDEX idx_record_type ON record (type_id);\nCREATE INDEX idx_record_faction ON record (faction_id);")
    nog_snip = ("-- dataset_nogeo (нет типа GEOMETRY, нет R-tree)\nCREATE TABLE record (\n    id VARCHAR PRIMARY KEY,\n    ...\n"
                "    lat DOUBLE NOT NULL CHECK (lat BETWEEN 59.20 AND 68.50),\n    lon DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50)\n);\n\n"
                "CREATE INDEX idx_record_lat ON record (lat);\nCREATE INDEX idx_record_lon ON record (lon);\n"
                "CREATE INDEX idx_record_lat_lon ON record (lat, lon);\nCREATE INDEX idx_record_type ON record (type_id);\n"
                "CREATE INDEX idx_record_faction ON record (faction_id);")
    S.append(Preformatted(geo_snip, code))
    S.append(Spacer(1, 6))
    S.append(Preformatted(nog_snip, code))
    P("Примечание: обычные индексы в DuckDB построены на структуре ART "
    "(adaptive radix tree), а не на классическом B-дереве. "
    "Классический B-tree в nogeo не реализован: DuckDB использует ART-индексы. "
    "Это ограничение выбранной СУБД. Расстояние в nogeo "
    "считается макросом haversine_m ")
    P("Загрузка выполнена командой INSERT INTO … SELECT … FROM read_csv(…) прямо из CSV-файлов; в geo-варианте геометрия "
      "строится функцией ST_Point(lon, lat) (порядок: долгота, широта), полигоны зон — ST_GeomFromText. После загрузки "
      "выполняются CREATE INDEX и ANALYZE.")

    # ---------------- 5 ----------------
    S.append(Paragraph("5. Время загрузки и размер базы", h1))
    if load:
        rows = [["Показатель", "geo", "nogeo"]]
        g, n = load["geo"], load["nogeo"]
        rows += [["Создание таблиц, с", fmt(g["ddl_s"], 3), fmt(n["ddl_s"], 3)],
                 ["Загрузка из CSV, с", fmt(g["load_s"], 3), fmt(n["load_s"], 3)],
                 ["Построение индексов, с", fmt(g["index_s"], 3), fmt(n["index_s"], 3)],
                 ["ANALYZE, с", fmt(g["analyze_s"], 3), fmt(n["analyze_s"], 3)],
                 ["Итого, с", fmt(g["total_s"], 3), fmt(n["total_s"], 3)],
                 ["Размер файла БД, МБ", fmt(g["file_size_bytes"] / 1e6, 1), fmt(n["file_size_bytes"] / 1e6, 1)],
                 ["Строк в record", fmt(g["rows"]["record"], 0), fmt(n["rows"]["record"], 0)]]
        tb = Table(rows, colWidths=[7 * cm, 4 * cm, 4 * cm])
        tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "T", 11), ("FONT", (0, 0), (-1, 0), "T-B", 11),
                                ("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6"))]))
        S.append(tb)
        S.append(Paragraph("Таблица 3. Загрузка и размер (результаты results/load_stats.json)", cap))
        same = "совпадают" if load.get("same_logical_data") else "НЕ совпадают"
        P(f"Контрольная сумма логических данных (id, name, lat, lon) в обеих базах {same}. Индексы в geo: "
          + esc(", ".join(g["indexes"])) + ".")
        if g.get("index_errors") or n.get("index_errors"):
            S.append(Paragraph("Ошибки построения индексов: " + esc(json.dumps(g.get("index_errors", []) + n.get("index_errors", []), ensure_ascii=False)), todo))
    else:
        S.append(Paragraph("Раздел заполняется автоматически после запуска scripts/load_db.py (данных пока нет).", todo))

    # ---------------- 6 ----------------
    S.append(Paragraph("6. Результаты измерений", h1))
    if not have:
        S.append(Paragraph("Замеры ещё не выполнены: запустите scripts/run_benchmark.py (или scripts/run_all.py) и "
                           "пересоберите отчёт. Числа в отчёт не вписываются вручную.", todo))
    else:
        P(f"Замеры выполнены на одной машине, для обоих вариантов с одинаковыми настройками DuckDB "
          f"(threads = {env['duckdb_settings']['threads']}, memory_limit = {env['duckdb_settings']['memory_limit']}). "
          f"Компьютер: {esc(env['os'])}, процессор: {esc(env['cpu'])}, логических ядер {env['cpu_count']}, ОЗУ {env['ram_gb']} ГБ. "
          f"Порядок: «холодный» запуск на новом соединении, {env['warmup_runs']} прогрева, затем {env['measured_runs']} замеров; "
          "в таблице min / median / max в миллисекундах. Запросы подготовлены командой PREPARE, параметры заданы через "
          "SET VARIABLE (значения подставляются в текст запроса перед PREPARE), поэтому разбор SQL во время не входит. Кэш операционной системы не сбрасывался, «холодный» запуск "
          "означает лишь новое соединение с пустым буферным пулом DuckDB.")
        title = {q["id"]: q["title"] for q in man["queries"]}
        by = {(r["query_id"], r["variant"]): r for r in summary}
        rows = [["Запрос", "Вар.", "min", "median", "max", "холод.", "строк"]]
        ratios = {}
        for q in man["queries"]:
            for v in ("geo", "nogeo"):
                r = by.get((q["id"], v))
                if not r:
                    continue
                rows.append([f"{q['id']} {title[q['id']]}" if v == "geo" else "", v, fmt(float(r["min_ms"])),
                             fmt(float(r["median_ms"])), fmt(float(r["max_ms"])), fmt(float(r["cold_ms"])), fmt(int(r["rows"]), 0)])
            if (q["id"], "geo") in by and (q["id"], "nogeo") in by:
                ratios[q["id"]] = float(by[(q["id"], "nogeo")]["median_ms"]) / max(float(by[(q["id"], "geo")]["median_ms"]), 1e-6)
        small_ps = ParagraphStyle("tp", fontName="T", fontSize=9, leading=10.5)
        data = [[Paragraph(c, small_ps) if i and j == 0 else c for j, c in enumerate(r)] for i, r in enumerate(rows)]
        tb = Table(data, colWidths=[6.3 * cm, 1.2 * cm, 1.8 * cm, 1.9 * cm, 1.8 * cm, 1.9 * cm, 1.6 * cm], repeatRows=1)
        st = [("FONT", (0, 0), (-1, -1), "T", 9.5), ("FONT", (0, 0), (-1, 0), "T-B", 9.5), ("GRID", (0, 0), (-1, -1), 0.4, colors.black),
              ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6")),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
        for i in range(1, len(rows), 2):
            st.append(("SPAN", (0, i), (0, i + 1)))
            st.append(("LINEBELOW", (0, i + 1), (-1, i + 1), 0.9, colors.black))
        tb.setStyle(TableStyle(st))
        S.append(tb)
        S.append(Paragraph("Таблица 4. Время выполнения запросов, мс (подробно: results/measurements.csv, results/summary.csv)", cap))

        S.append(Paragraph("Использование индексов (по EXPLAIN)", h2))
        rows = [["Запрос", "geo", "nogeo"]]
        ub = {(r["query_id"], r["variant"]): r for r in usage}
        for q in man["queries"]:
            if (q["id"], "geo") in ub:
                rows.append([q["id"], Paragraph(esc(ub[(q["id"], "geo")]["index_used"]), small_ps),
                             Paragraph(esc(ub[(q["id"], "nogeo")]["index_used"]), small_ps)])
        tb = Table(rows, colWidths=[2 * cm, 6.8 * cm, 6.8 * cm], repeatRows=1)
        tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "T", 9.5), ("FONT", (0, 0), (-1, 0), "T-B", 9.5),
                                ("GRID", (0, 0), (-1, -1), 0.4, colors.black), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6"))]))
        S.append(tb)
        S.append(Paragraph("Таблица 5. Индексы, обнаруженные в планах выполнения", cap))
        bad = [k for k, v in (runlog or {}).get("queries", {}).items() if not v.get("rows_ok") or v.get("counts_ok") is False]
        if bad:
            S.append(Paragraph("Результат не совпал с независимым расчётом (numpy) для: " + ", ".join(bad) +
                               ". Требуется разбор до сдачи.", todo))
        else:
            P("Число строк и счётчики каждого запроса сверены с независимым расчётом на numpy по CSV "
              "(scripts/expected_counts.py); расхождений нет. Все запросы возвращают непустой результат.")
        if runlog and runlog.get("notes"):
            P("Примечания запуска: " + esc("; ".join(runlog["notes"])) + ".")

        # ---------------- 7: планы ----------------
        S.append(Paragraph("7. Примеры планов выполнения", h1))
        shown = []
        for qid, v in (("q14", "geo"), ("q03", "geo"), ("q03", "nogeo"), ("q02", "geo")):
            f = PLANS / f"{qid}_{v}.txt"
            if f.exists():
                txt = f.read_text(encoding="utf-8").split("----- EXPLAIN -----")[1].split("----- EXPLAIN ANALYZE -----")[0].strip()
                lines = txt.splitlines()
                if len(lines) > 36:
                    lines = lines[:36] + ["... (полностью в results/plans/)"]
                shown.append((qid, v, "\n".join(lines)))
        for qid, v, txt in shown:
            S.append(KeepTogether([Paragraph(f"{qid} ({title[qid]}), вариант {v}", h2), Preformatted(txt, code)]))
            S.append(Spacer(1, 4))
        P("Полные планы (EXPLAIN и EXPLAIN ANALYZE) для всех запросов сохранены в results/plans/.")

        # ---------------- эксперимент ----------------
        exp_rows = cload(RESULTS / "index_experiment.csv")
        S.append(Paragraph("Эксперимент: размер окна и выгода R-tree", h2))
        slope = None
        cross = []
        if exp_rows:
            P("Один и тот же запрос «записи в окне вокруг центра Сыктывкара» выполнен для окон разного размера тремя способами: "
              "через R-tree (ST_Intersects по столбцу geom), полным просмотром с ST_Intersects по точке, собранной из lat/lon "
              "(индекс применить нельзя), и полным просмотром с условием BETWEEN по числовым столбцам (как в nogeo). "
              "Использованный способ проверялся по плану. Время: медиана 5 замеров, мс (results/index_experiment.csv).")
            byw = {}
            for r in exp_rows:
                byw.setdefault(r["window_deg"], {})[r["mode"]] = r
            rows = [["Окно, град.", "Строк", "R-tree", "Seq + ST_*", "Seq lat/lon"]]
            pts = []
            bad_plan = []
            for w, d in byw.items():
                i, g, c = d.get("index"), d.get("seq_geom"), d.get("seq_cols")
                if not (i and g and c):
                    continue
                rows.append([w, fmt(int(i["rows"]), 0), fmt(float(i["median_ms"])), fmt(float(g["median_ms"])), fmt(float(c["median_ms"]))])
                if i["plan_index"] == "1" and g["plan_index"] == "0" and c["plan_index"] == "0":
                    cross.append((int(i["rows"]), float(i["median_ms"]), float(g["median_ms"]), float(c["median_ms"])))
                    pts.append((int(i["rows"]), float(i["median_ms"])))
                else:
                    bad_plan.append(w)
            tb = Table(rows, colWidths=[3.6 * cm, 2.4 * cm, 3 * cm, 3 * cm, 3 * cm], repeatRows=1)
            tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "T", 10), ("FONT", (0, 0), (-1, 0), "T-B", 10),
                                    ("GRID", (0, 0), (-1, -1), 0.4, colors.black), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6"))]))
            S.append(tb)
            S.append(Paragraph("Таблица 6. Время выборки по окну, мс: R-tree и два варианта полного просмотра", cap))
            if bad_plan:
                S.append(Paragraph("В окнах " + ", ".join(bad_plan) + " способ выполнения в плане не совпал с задуманным; "
                                   "эти окна исключены из выводов.", todo))
            if len(pts) >= 2:
                pts.sort()
                slope = (pts[-1][1] - pts[0][1]) / max(pts[-1][0] - pts[0][0], 1)
        else:
            S.append(Paragraph("Файл results/index_experiment.csv не найден (запустите scripts/index_experiment.py).", todo))

        # ---------------- 8: выводы ----------------
        S.append(Paragraph("8. Выводы", h1))
        mt = {(r["query_id"], r["variant"]): float(r["median_ms"]) for r in summary}
        ratios = {q: mt[(q, "nogeo")] / mt[(q, "geo")] for q in title if (q, "geo") in mt and (q, "nogeo") in mt}
        geo_faster = [q for q, r in ratios.items() if r > 1.1]
        nog_faster = [q for q, r in ratios.items() if r < 0.9]
        similar = [q for q in ratios if q not in geo_faster and q not in nog_faster]
        used_rtree = [q for q in ratios if ub.get((q, "geo"), {}).get("index_used", "").startswith("R-tree")]
        used_nog = [q for q in ratios if not ub.get((q, "nogeo"), {}).get("index_used", "").startswith("индекс не")]
        P("<b>Общий результат.</b> Отношение = медиана nogeo / медиана geo (больше 1: быстрее geo). "
          f"geo быстрее nogeo заметно (более чем на 10%) в запросах: {', '.join(geo_faster) or 'ни в одном'}; "
          f"nogeo быстрее: {', '.join(nog_faster) or 'ни в одном'}; примерно одинаково: {', '.join(similar) or 'ни в одном'}. "
          "Отношения: " + ", ".join(f"{q}: {fmt(r, 2)}" for q, r in ratios.items()) + ".")
        P("<b>Где применяется R-tree.</b> В планах geo обращение к пространственному индексу (Rtree Index Scan) найдено у запросов: "
          + (", ".join(used_rtree) or "ни одного") + ". У остальных geo-запросов оптимизатор выбрал полный просмотр таблицы: "
          "для KNN (ORDER BY расстояние LIMIT N) индекс в DuckDB spatial не применяется вообще, а для радиусных и оконных "
          "запросов с большой выборкой оптимизатор выбирает Seq Scan по порогу rtree_index_scan_ratio (по умолчанию 0,075).")
        if cross:
            wins_g = [c for c in cross if c[1] < c[2]]
            wins_c = [c for c in cross if c[1] < c[3]]
            P("<b>Где индекс даёт выигрыш.</b> По эксперименту (таблица 6) R-tree быстрее полного просмотра с ST_Intersects "
              + (f"только на малых выборках: до {max(c[0] for c in wins_g)} строк из 50 000 "
                 f"({fmt(100 * max(c[0] for c in wins_g) / 50000, 1)}% таблицы)" if wins_g else "ни в одном окне")
              + ". По сравнению с условием BETWEEN по обычным столбцам lat/lon индекс быстрее "
              + (f"до {max(c[0] for c in wins_c)} строк" if wins_c else "ни в одном окне")
              + ": такой просмотр на 50 000 строк занимает единицы миллисекунд и обгоняет индекс по геометрии.")
            if slope is not None:
                P("<b>Почему так.</b> Время индексного пути растёт с числом найденных строк: по эксперименту около "
                  f"{fmt(slope, 3)} мс на каждую строку результата (строки достаются по идентификаторам). "
                  "Полный просмотр в DuckDB читает столбцы блоками с векторным выполнением, и на 50 000 строк время почти не "
                  "зависит от размера окна. Поэтому индекс окупается только на очень селективных запросах. Это объяснение "
                  "вероятное, оно подтверждено только измерениями таблицы 6; внутреннее устройство индекса отдельно не исследовалось.")
        P("<b>Почему geo медленнее в большинстве запросов.</b> В geo-варианте геометрия хранится в столбце GEOMETRY и для каждой "
          "строки декодируется функциями ST_*, а в nogeo условие вычисляется по обычным столбцам DOUBLE с векторной "
          "фильтрацией. При полном просмотре это даёт заметную разницу (см. отношения выше). Для запросов, "
          "которые обращаются к геометрии лишь для точных расстояний после отбора по bbox, разница мала.")
        P("<b>nogeo.</b> Индексы по (lat, lon) и по отдельным столбцам созданы. "
            + ("В планах nogeo они использованы в запросах: " + ", ".join(used_nog) + ". "
                if used_nog else "В планах nogeo они не использованы ни в одном запросе. ")
            + "В остальных случаях DuckDB выбрал Seq Scan с условиями внутри сканирования: "
          "индексы на основе ART подключаются только при очень малой доле выбираемых строк, а выборки по "
          "радиусу и окну здесь составляют проценты таблицы. Для KNN полный просмотр ожидаем: нужно вычислить расстояние "
          "до всех точек, индекс по lat/lon этому не помогает.")
        P("<b>Аппроксимация в nogeo.</b> Радиус через прямоугольник и гаверсинус даёт тот же результат, что и geo (число строк "
          "совпало с независимым расчётом). Для q09 вместо полигонов зон используются их охватывающие прямоугольники; они "
          "перекрываются, поэтому одна запись может попасть в несколько зон, и сумма по зонам больше числа записей "
          f"({fmt((exp or {}).get('q09', {}).get('nogeo_total', 0), 0)} против "
          f"{fmt((exp or {}).get('q09', {}).get('geo_total', 0), 0)}). Это ограничение аппроксимации, а не ошибка запроса.")
        P("<b>Особенности DuckDB.</b> (1) ST_Point принимает порядок (долгота, широта), а в версии 2.0 функции вроде "
          "ST_Distance_Sphere требуют явной настройки SET geometry_always_xy = true; (2) R-tree применяется оптимизатором "
          "только к фильтрам вида ST_Intersects / ST_Within и подобным с константным аргументом и только если оценка "
          "селективности ниже порога rtree_index_scan_ratio; (3) обычные индексы построены на ART, а не на B-дереве; "
          "(4) для надёжного попадания значений параметров в план они подставляются в текст запроса как константы "
          "перед PREPARE; (5) DuckDB ориентирована на аналитику: на 50 000 строк полный просмотр очень быстр, поэтому "
          "выигрыш индексов в абсолютных числах невелик. Результаты получены на одном компьютере, значения времени "
          "зависят от его конфигурации.")

   # ---------------- 9 ----------------
    S.append(Paragraph("9. Репозиторий и запуск", h1))
    P("Ссылка на репозиторий: "
      "<link href='https://github.com/vngusa/AtomicHeart-DuckDB' color='blue'>"
      "https://github.com/vngusa/AtomicHeart-DuckDB</link>. "
      "Каталог проекта и пошаговая инструкция запуска приведены в README.md. "
      "Кратко: pip install -r generator/requirements.txt, затем python scripts/run_all.py. "
      "Ключ GigaChat задаётся переменной окружения GIGACHAT_CREDENTIALS "
      "(файл .env.example показывает формат) и в репозиторий не коммитится.")
      
    def footer(canvas, doc):
        if doc.page > 1:
            canvas.setFont("T", 10)
            canvas.drawCentredString(A4[0] / 2, 1.2 * cm, str(doc.page))

    out = ROOT / "report.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=3 * cm, rightMargin=1.5 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title="Практическое задание: Atomic Heart, DuckDB + Spatial",
                            author="Глушко Иван Олегович")
    doc.build(S, onFirstPage=footer, onLaterPages=footer)
    print("report.pdf:", "полный отчёт" if have else "без замеров (их ещё нет)")


if __name__ == "__main__":
    main()
