"""Общие функции для скриптов: пути, чтение манифеста, разбор SQL."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_DIR = ROOT / "db"
RESULTS = ROOT / "results"
PLANS = RESULTS / "plans"
QUERIES = ROOT / "queries"
DDL = ROOT / "ddl"
VARIANTS = ("geo", "nogeo")

# одинаковые настройки DuckDB для обоих вариантов
DUCK_SETTINGS = {"threads": 4, "memory_limit": "2GB"}


def utf8_stdout():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def manifest():
    return json.loads((QUERIES / "manifest.json").read_text(encoding="utf-8"))


def query_file(variant, q):
    return QUERIES / variant / f"{q['id']}_{q['slug']}.sql"


def strip_sql_comments(sql):
    return "\n".join(re.sub(r"--.*$", "", line) for line in sql.splitlines()).strip().rstrip(";").strip()


def split_statements(text):
    """Делит SQL-скрипт на отдельные команды (в DDL нет ';' внутри строк и комментариев)."""
    clean = "\n".join(re.sub(r"--.*$", "", line) for line in text.splitlines())
    return [s.strip() for s in clean.split(";") if s.strip()]


def query_params(man, q):
    """Параметры запроса: общие + свои + производные (dlat, dlon для радиусных запросов)."""
    import math
    p = dict(man["common_params"])
    p.update(q["params"])
    if "r_m" in p:
        R = man["earth_radius_m"]
        p["dlat"] = p["r_m"] / (R * math.pi / 180)
        p["dlon"] = math.degrees(math.asin(math.sin(p["r_m"] / R) / math.cos(math.radians(p["lat0"]))))
        # готовые константы: R-tree подхватывается оптимизатором только при константных границах окна
        p["env_min_lon"] = round(p["lon0"] - p["dlon"], 9)
        p["env_max_lon"] = round(p["lon0"] + p["dlon"], 9)
        p["env_min_lat"] = round(p["lat0"] - p["dlat"], 9)
        p["env_max_lat"] = round(p["lat0"] + p["dlat"], 9)
    return p
