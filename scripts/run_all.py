#!/usr/bin/env python3
"""Весь конвейер одной командой: генерация -> проверка -> загрузка в DuckDB -> замеры -> ER -> отчёт.
    python scripts/run_all.py                 # тексты: GigaChat, если задан ключ, иначе офлайн-шаблоны
    python scripts/run_all.py --skip-generate # данные уже сгенерированы
"""
import argparse
import subprocess
import sys

from common import ROOT


def step(title, *cmd):
    print(f"\n=== {title} ===", flush=True)
    r = subprocess.run([sys.executable, *cmd], cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"Шаг «{title}» завершился с ошибкой ({r.returncode})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-generate", action="store_true")
    ap.add_argument("--text-source", default="auto", choices=["auto", "gigachat", "offline", "cache"])
    a = ap.parse_args()
    if not a.skip_generate:
        step("Генерация датасета", "generator/generate.py", "--text-source", a.text_source)
    step("Проверка датасета", "generator/validate.py")
    step("Эталонные числа строк", "scripts/expected_counts.py")
    step("Загрузка в DuckDB", "scripts/load_db.py")
    step("Замеры запросов", "scripts/run_benchmark.py")
    step("Эксперимент с R-tree", "scripts/index_experiment.py")
    step("ER-диаграмма", "scripts/make_er.py")
    step("Отчёт report.pdf", "scripts/build_report.py")
    print("\nГотово: results/measurements.csv, results/plans/, report.pdf")


if __name__ == "__main__":
    main()
