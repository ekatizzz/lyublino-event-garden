from pathlib import Path
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

OUT = Path("/Users/a1/Downloads/lyublino_gis_package/output/section5_flow_maps")
OUT.mkdir(parents=True, exist_ok=True)

FILES = [
    ("03_heatmap_ordinary.gpkg", "ОБЫЧНЫЙ СЦЕНАРИЙ", "05_4_heatmap_ordinary"),
    ("04_heatmap_event.gpkg", "СОБЫТИЙНЫЙ СЦЕНАРИЙ", "05_4_heatmap_event"),
]

def find_file(name):
    for p in Path("/Users/a1/Downloads/lyublino_gis_package/output").rglob(name):
        return p
    raise FileNotFoundError(f"Файл не найден: {name}")

for filename, title, prefix in FILES:
    path = find_file(filename)
    gdf = gpd.read_file(path)

    field = "activity_index"
    if field not in gdf.columns:
        candidates = [c for c in gdf.columns if "index" in c.lower() or "score" in c.lower()]
        if not candidates:
            raise ValueError(f"Нет поля интенсивности в {filename}. Поля: {list(gdf.columns)}")
        field = candidates[0]

    gdf[field] = gdf[field].astype(float)
    gdf = gdf[gdf[field].notna()]

    fig, ax = plt.subplots(figsize=(16.54, 11.69))
    fig.patch.set_facecolor("#F6F3EF")
    ax.set_facecolor("#F6F3EF")

    cmap = mpl.colors.LinearSegmentedColormap.from_list(
        "lyublino_activity",
        ["#F2E9D8", "#E8C477", "#E89A55", "#D96348", "#9E3048"]
    )

    gdf.plot(
        column=field,
        ax=ax,
        cmap=cmap,
        vmin=0,
        vmax=100,
        linewidth=0,
        legend=False
    )

    bounds = gdf.total_bounds
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    pad = max(width, height) * 0.045
    ax.set_xlim(bounds[0]-pad, bounds[2]+pad)
    ax.set_ylim(bounds[1]-pad, bounds[3]+pad)
    ax.set_aspect("equal")
    ax.axis("off")

    fig.text(0.08, 0.91, "УСАДЬБА ЛЮБЛИНО  /  АНАЛИЗ ПРОСТРАНСТВЕННОЙ АКТИВНОСТИ",
             fontsize=10, color="#795B50", fontweight="medium")
    fig.text(0.08, 0.855, title, fontsize=25, color="#3E292B", fontweight="bold")
    fig.text(0.08, 0.815,
             "Модель распределения потенциальной активности посетителей • шкала 0–100",
             fontsize=11, color="#6D6260")

    cax = fig.add_axes([0.79, 0.24, 0.025, 0.48])
    norm = mpl.colors.Normalize(vmin=0, vmax=100)
    cb = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
    cb.set_label("ИНТЕНСИВНОСТЬ", fontsize=10, color="#4E3B38", labelpad=14)
    cb.set_ticks([0, 25, 50, 75, 100])
    cb.ax.tick_params(labelsize=9, colors="#4E3B38")
    cb.outline.set_visible(False)

    fig.text(0.08, 0.075,
             "Пространственная модель • Значения отражают относительную интенсивность, не фактическое количество посетителей",
             fontsize=9, color="#756966")
    fig.text(0.92, 0.075, "R&K  /  LYUBLINO", ha="right",
             fontsize=10, color="#795B50", fontweight="bold")

    png = OUT / f"{prefix}.png"
    pdf = OUT / f"{prefix}.pdf"

    fig.savefig(png, dpi=300, facecolor=fig.get_facecolor(), bbox_inches="tight")
    fig.savefig(pdf, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    print(f"ГОТОВО: {filename}")
    print(f"PNG: {png}")
    print(f"PDF: {pdf}")

print("\nЭКСПОРТ ОБЕИХ ТЕПЛОВЫХ КАРТ ЗАВЕРШЁН.")
