#!/usr/bin/env python3
"""Рисует ER-диаграмму схемы в 3НФ -> results/er_diagram.png"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

from common import RESULTS

ROW = 0.34
W = 3.3
TABLES = {
    "record_type": (0.6, 11.6, [("id", "PK"), ("name", "")]),
    "category": (0.6, 9.4, [("id", "PK"), ("name", "")]),
    "appearance": (0.6, 7.2, [("id", "PK"), ("name", "")]),
    "ability": (0.6, 3.6, [("id", "PK"), ("name", "")]),
    "record": (7.0, 11.9, [("id", "PK"), ("type_id", "FK"), ("place_id", "FK"), ("faction_id", "FK"),
                           ("category_id", "FK"), ("appearance_id", "FK"), ("image_id", "FK"),
                           ("name", ""), ("name_orig", ""), ("description", ""), ("danger", ""),
                           ("lat", ""), ("lon", ""), ("geom  (только geo)", "")]),
    "record_ability": (7.0, 5.4, [("record_id", "PK,FK"), ("ability_id", "PK,FK")]),
    "faction": (13.4, 12.2, [("id", "PK"), ("name", ""), ("parent_id", "FK")]),
    "image": (13.4, 9.7, [("id", "PK"), ("filename", ""), ("source_url", "")]),
    "place": (13.4, 7.6, [("id", "PK"), ("name", ""), ("lat", ""), ("lon", ""), ("geom  (только geo)", "")]),
    "municipality": (13.4, 4.9, [("id", "PK"), ("name", ""), ("place_id", "FK"),
                                 ("geom  (geo)", ""), ("min/max lat, lon  (nogeo)", "")]),
}


def box(name):
    x, ytop, cols = TABLES[name]
    h = ROW * (len(cols) + 1)
    return x, ytop - h, W, h


def row_y(name, col):
    x, ytop, cols = TABLES[name]
    idx = [c[0] for c in cols].index(col)
    return ytop - ROW * (idx + 1.5)


def main():
    fig, ax = plt.subplots(figsize=(15, 9.6))
    ax.set_xlim(0, 18.2)
    ax.set_ylim(2.2, 12.8)
    ax.axis("off")
    for name, (x, ytop, cols) in TABLES.items():
        bx, by, w, h = box(name)
        ax.add_patch(Rectangle((bx, by), w, h, fc="white", ec="#333333", lw=1.2, zorder=2))
        ax.add_patch(Rectangle((bx, ytop - ROW), w, ROW, fc="#dde6f0", ec="#333333", lw=1.2, zorder=3))
        ax.text(bx + w / 2, ytop - ROW / 2, name, ha="center", va="center", fontsize=10, fontweight="bold", zorder=4)
        for i, (c, k) in enumerate(cols):
            y = ytop - ROW * (i + 1.5)
            ax.text(bx + 0.12, y, c, ha="left", va="center", fontsize=8.5, zorder=4,
                    family="DejaVu Sans Mono", fontweight="bold" if "PK" in k else "normal")
            if k:
                ax.text(bx + w - 0.1, y, k, ha="right", va="center", fontsize=7.5, color="#555555", zorder=4)

    def link(src, col, dst, side_src="r", side_dst="l", rad=0.0, label=("N", "1")):
        sx, sy, sw, sh = box(src)
        dx, dy, dw, dh = box(dst)
        y1 = row_y(src, col)
        x1 = sx + sw if side_src == "r" else sx
        x2 = dx if side_dst == "l" else dx + dw
        y2 = row_y(dst, "id") if dst != "record" else row_y("record", "id")
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11, lw=1,
                                     color="#444444", connectionstyle=f"arc3,rad={rad}", zorder=1))
        ax.text(x1 + (0.15 if side_src == "r" else -0.15), y1 + 0.13, label[0], fontsize=8,
                ha="left" if side_src == "r" else "right", color="#222222")
        ax.text(x2 + (-0.15 if side_dst == "l" else 0.15), y2 + 0.13, label[1], fontsize=8,
                ha="right" if side_dst == "l" else "left", color="#222222")

    link("record", "type_id", "record_type", "l", "r", 0.0)
    link("record", "category_id", "category", "l", "r", 0.0)
    link("record", "appearance_id", "appearance", "l", "r", 0.0)
    link("record", "faction_id", "faction", "r", "l", 0.0)
    link("record", "place_id", "place", "r", "l", 0.0)
    link("record", "image_id", "image", "r", "l", 0.0)
    rx, ry, rw, rh = box("record")
    ax_, ay_, aw_, ah_ = box("record_ability")
    ax.add_patch(FancyArrowPatch((ax_ + aw_ / 2, ay_ + ah_), (rx + rw / 2, ry), arrowstyle="-|>", mutation_scale=11,
                                 lw=1, color="#444444", zorder=1))
    ax.text(ax_ + aw_ / 2 + 0.12, ay_ + ah_ + 0.12, "N", fontsize=8)
    ax.text(rx + rw / 2 + 0.12, ry - 0.3, "1", fontsize=8)
    link("record_ability", "ability_id", "ability", "l", "r", 0.0)
    mx, my, mw, mh = box("municipality")
    px, py, pw, ph = box("place")
    ax.add_patch(FancyArrowPatch((mx + mw / 2, my + mh), (px + pw / 2, py), arrowstyle="-|>", mutation_scale=11,
                                 lw=1, color="#444444", zorder=1))
    ax.text(mx + mw / 2 + 0.12, my + mh + 0.12, "N", fontsize=8)
    ax.text(px + pw / 2 + 0.12, py - 0.3, "1", fontsize=8)
    # самосвязь faction.parent_id -> faction.id
    fx, fy, fw, fh = box("faction")
    y1, y2 = row_y("faction", "parent_id"), row_y("faction", "id")
    xo = fx + fw + 0.45
    ax.plot([fx + fw, xo, xo], [y1, y1, y2], color="#444444", lw=1, zorder=1)
    ax.add_patch(FancyArrowPatch((xo, y2), (fx + fw, y2), arrowstyle="-|>", mutation_scale=11, lw=1,
                                 color="#444444", zorder=1))
    ax.text(xo + 0.12, (y1 + y2) / 2, "parent_id", fontsize=7.5, color="#555555", rotation=90, va="center")
    ax.text(8.8, 2.45, "Связь «запись - способность» многие-ко-многим вынесена в таблицу record_ability",
            ha="center", fontsize=9, color="#333333")
    RESULTS.mkdir(exist_ok=True)
    fig.savefig(RESULTS / "er_diagram.png", dpi=170, bbox_inches="tight", facecolor="white")
    print("results/er_diagram.png")


if __name__ == "__main__":
    main()
