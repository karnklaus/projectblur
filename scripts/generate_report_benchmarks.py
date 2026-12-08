"""Render report figures from preserved JSON evidence; never run inference.

Requires matplotlib. Run from any directory with Python 3.11 or newer.
Existing outputs are refused unless --replace-generated is explicitly passed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DETECTORS = (
    ("YuNet", "yunet", "yunet"),
    ("SCRFD-500m", "scrfd_det_500m", "scrfd500m"),
    ("SCRFD-2.5g", "scrfd_det_2.5g", "scrfd2.5g"),
    ("SCRFD-10g", "scrfd_det_10g", "scrfd10g"),
)
DET_COLUMNS = ["Detector", "Recall@0.5", "Precision@0.5", "Small Recall@0.5",
               "CPU Latency (ms)", "DirectML Latency (ms)"]
VCAM_COLUMNS = ["Test Case", "Provider", "Method", "Unique FPS",
                "Mean Processing (ms)", "P95 Processing (ms)"]
OUTPUTS = ["detector_accuracy_latency.png", "detector_accuracy_directml_latency.png",
           "scrfd_resolution_tradeoff.png", "virtual_camera_performance.png",
           "detector_benchmark_summary.csv", "detector_benchmark_summary.png",
           "virtual_camera_benchmark_summary.csv", "virtual_camera_benchmark_summary.png",
           "BENCHMARK_SOURCES.md", "validation.json"]


def digest(path: Path) -> str:
    """Return the SHA-256 of a file without modifying it."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: Any) -> float:
    """Reject missing, nonnumeric, or nonfinite measurements."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Invalid benchmark measurement: {value!r}")
    return value


def load_data(root: Path) -> dict[str, Any]:
    """Join the documented cross-model cohort and final virtual-camera cohort."""
    records: dict[str, dict[str, Any]] = {}
    groups: dict[str, list[str]] = {"detector": [], "resolution": [], "vcam": []}

    def read(pattern: str, group: str) -> dict[str, Any]:
        matches = sorted((root / "artifacts/benchmarks").glob(pattern))
        if len(matches) != 1:
            raise ValueError(f"Expected one source for {pattern}, found {len(matches)}")
        name = matches[0].relative_to(root).as_posix()
        record = json.loads(matches[0].read_text(encoding="utf-8"))
        records[name] = record
        groups[group].append(name)
        return record

    def accuracy(record: dict[str, Any]) -> list[float]:
        metrics = [m for m in record["results_by_confidence"] if m["confidence"] == 0.5]
        if len(metrics) != 1 or record["iou_threshold"] != 0.5:
            raise ValueError("Accuracy requires confidence 0.5 and matching IoU 0.5")
        m = metrics[0]
        return [number(m["recall"]), number(m["precision"]),
                number(m["recall_by_size"]["small"]["recall"])]

    def latency(label: str, group: str) -> tuple[dict[str, Any], dict[str, Any]]:
        pair = tuple(read(f"projectblur_onnx_{label}_{provider}_20260916T{hour}*.json", group)
                     for provider, hour in (("cpuexecutionprovider", "093" if group == "detector" else "152"),
                                            ("dmlexecutionprovider", "093" if group == "detector" else "152")))
        for record, provider in zip(pair, ("CPUExecutionProvider", "DmlExecutionProvider")):
            if record["active_provider"] != provider:
                raise ValueError(f"Unexpected active provider: {record['active_provider']}")
        return pair

    detectors = []
    for name, accuracy_label, speed_label in DETECTORS:
        a = read(f"projectblur_widerface_{accuracy_label}_edge640_full.json", "detector")
        cpu, gpu = latency(speed_label, "detector")
        if a["model"]["files"][0]["sha256"] != cpu["model"]["files"][0]["sha256"] or cpu["model"] != gpu["model"]:
            raise ValueError(f"Model identity mismatch for {name}")
        detectors.append([name, *accuracy(a), number(cpu["mean_ms"]), number(gpu["mean_ms"])])

    resolution = []
    for size in (320, 480, 640):
        a = read(f"projectblur_widerface_scrfd_det_2.5g_in{size}_full.json", "resolution")
        cpu, gpu = latency(f"scrfd2.5g_in{size}", "resolution")
        if a["model_input_size"] != size or cpu["input_shape"][-2:] != [size, size] or gpu["input_shape"][-2:] != [size, size]:
            raise ValueError("Resolution source mismatch")
        if a["model"] != cpu["model"] or cpu["model"] != gpu["model"]:
            raise ValueError("Resolution model mismatch")
        metrics = accuracy(a)
        resolution.append([size, metrics[0], metrics[2], number(cpu["mean_fps"]), number(gpu["mean_fps"])])

    vcam = []
    configs = []
    for case in ("ceiling-obs", "cpu-0face", "cpu-gauss1-int2", "cpu-gauss1", "cpu-pix1", "gpu-gauss1", "gpu-pix1"):
        record = read(f"projectblur_vcam_fps_fix2-{case}_*.json", "vcam")
        config, result = record["config"], record["result"]
        configs.append(config)
        vcam.append([config["label"], config["provider"], config["method"],
                     number(result["unique_fps"]), number(result["processing_ms_mean"]),
                     number(result["processing_ms_p95"])])
    if len({c["fps"] for c in configs}) != 1:
        raise ValueError("Virtual-camera target rates differ")

    # CSVs are cross-checks, never substituted for raw measurements.
    with (root / "artifacts/charts/detector_pareto_recall_vs_latency.csv").open(newline="", encoding="utf-8") as f:
        legacy_det = list(csv.DictReader(f))
    for actual, legacy in zip(detectors, legacy_det, strict=True):
        if actual[0] != legacy["detector"] or actual[1:] != [float(legacy[k]) for k in ("recall_0.5", "precision_0.5", "small_recall_0.5", "cpu_ms", "dml_ms")]:
            raise ValueError("Detector CSV disagrees with raw JSON; report discrepancy before proceeding")
    with (root / "artifacts/charts/scrfd2.5g_recall_vs_resolution.csv").open(newline="", encoding="utf-8") as f:
        legacy_res = list(csv.DictReader(f))
    for actual, legacy in zip(resolution, legacy_res, strict=True):
        expected = [int(legacy["input_size"]), float(legacy["recall_0.5"]), float(legacy["small_recall_0.5"]), float(legacy["cpu_fps"]), float(legacy["dml_fps"])]
        if actual[:3] != expected[:3] or [round(v, 1) for v in actual[3:]] != expected[3:]:
            raise ValueError("Resolution CSV disagrees beyond display rounding")
    return dict(detectors=detectors, resolution=resolution, vcam=vcam, configs=configs,
                records=records, groups=groups, target_fps=configs[0]["fps"])


def render(data: dict[str, Any], output: Path) -> None:
    """Render six white-background PNGs at 300 DPI and two exact-value CSVs."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise RuntimeError("Install matplotlib in the Python environment used for this script") from error
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                                "axes.titlesize": 12, "axes.labelsize": 11,
                                "figure.facecolor": "white", "savefig.facecolor": "white"})
    colors = ["#23618e", "#b75b20", "#37805c", "#79529b"]

    def style(ax: Any) -> None:
        ax.grid(True, color="#dddddd", linewidth=0.6, alpha=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)

    def save(fig: Any, name: str) -> None:
        fig.savefig(output / name, dpi=300, metadata={"Software": "ProjectBlur report figure generator"})
        plt.close(fig)

    for column, provider, name in ((4, "CPU", OUTPUTS[0]), (5, "DirectML", OUTPUTS[1])):
        fig, ax = plt.subplots(figsize=(7.2, 4.5), layout="constrained")
        for index, row in enumerate(data["detectors"]):
            ax.scatter(row[column], row[1], color=colors[index], s=65, zorder=3)
            offset = (10, -19) if provider == "DirectML" and index == 2 else (10, 8)
            ax.annotate(row[0], (row[column], row[1]), xytext=offset, textcoords="offset points", fontsize=11)
        ax.margins(x=0.28, y=0.25)
        ax.set(xlabel=f"{provider} Latency (ms)", ylabel="Recall@0.5",
               title="Detector Accuracy–Latency Trade-off")
        style(ax)
        fig.supxlabel("Latency: raw ONNX forward pass; recall: WIDER FACE validation, IoU 0.5", fontsize=9)
        save(fig, name)

    rows = data["resolution"]
    sizes = [r[0] for r in rows]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 7), layout="constrained")
    fig.suptitle("SCRFD-2.5g Input Resolution Trade-off", fontsize=14)
    for index, label, color in ((1, "Recall@0.5", colors[0]), (2, "Small-face Recall@0.5", colors[1])):
        axes[0].plot(sizes, [r[index] for r in rows], "o-", label=label, color=color)
    axes[0].set(title="(a) Detection Recall vs Input Size", ylabel="Recall", ylim=(0, 0.55))
    axes[0].legend(loc="upper left", fontsize=10)
    for index, label, color in ((3, "CPU FPS", colors[0]), (4, "DirectML FPS", colors[1])):
        axes[1].plot(sizes, [r[index] for r in rows], "o-", label=label, color=color)
    axes[1].set(title="(b) Processing Speed vs Input Size", ylabel="FPS", ylim=(0, 145))
    axes[1].legend(fontsize=10)
    for ax in axes:
        ax.set_xticks(sizes)
        ax.set_xlabel("SCRFD input size (px)")
        style(ax)
    fig.supxlabel("FPS: raw ONNX forward pass, not complete pipeline throughput", fontsize=9)
    save(fig, OUTPUTS[2])

    rows = data["vcam"]
    x = list(range(len(rows)))
    labels = [r[0].replace("fix2-", "fix2-\n", 1) for r in rows]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 8.2), layout="constrained")
    fig.suptitle("Virtual Camera Throughput and Processing Latency", fontsize=13)
    axes[0].bar(x, [r[3] for r in rows], color=[colors[2] if r[1] == "none" else colors[0] if r[1] == "cpu" else colors[1] for r in rows])
    axes[0].axhline(data["target_fps"], linestyle="--", color="#555555", label=f"{data['target_fps']} FPS target")
    axes[0].set(title="(a) Unique Output FPS by Test Case", ylabel="Unique FPS", ylim=(0, 36))
    axes[0].legend(fontsize=9, loc="upper right")
    for column, shift, label, color in ((4, -0.2, "Mean", colors[0]), (5, 0.2, "P95", colors[1])):
        axes[1].bar([v + shift for v in x], [r[column] for r in rows], width=0.4, label=label, color=color)
    axes[1].set(title="(b) Processing Latency by Test Case", ylabel="Processing time (ms)")
    axes[1].legend(fontsize=10)
    for ax in axes:
        ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=9)
        ax.set_xlabel("Benchmark case (exact artifact label)")
        style(ax)
    fig.supxlabel("Synthetic source; OBS sink; cpu/gpu/none are recorded provider preferences", fontsize=9)
    save(fig, OUTPUTS[3])

    for rows, columns, stem in ((data["detectors"], DET_COLUMNS, "detector"), (data["vcam"], VCAM_COLUMNS, "virtual_camera")):
        with (output / f"{stem}_benchmark_summary.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)
        cells = [[f"{v:.4f}" if stem == "detector" and 1 <= i <= 3 else f"{v:.2f}" if isinstance(v, (float, int)) else str(v)
                  for i, v in enumerate(row)] for row in rows]
        headers = ["Detector", "Recall\n@0.5", "Precision\n@0.5", "Small Recall\n@0.5", "CPU Latency\n(ms)", "DirectML Latency\n(ms)"] if stem == "detector" else ["Test Case", "Provider", "Method", "Unique\nFPS", "Mean Processing\n(ms)", "P95 Processing\n(ms)"]
        fig, ax = plt.subplots(figsize=(7.2, 2.5 if stem == "detector" else 3.4), layout="constrained")
        ax.axis("off")
        ax.set_title("Detector Benchmark Summary" if stem == "detector" else "Virtual Camera Benchmark Summary", pad=12)
        widths = [0.20, 0.13, 0.14, 0.16, 0.16, 0.21] if stem == "detector" else [0.32, 0.10, 0.12, 0.10, 0.18, 0.18]
        if stem == "virtual_camera":
            cells = [[row[0].replace("fix2-", "fix2-\n", 1), *row[1:]] for row in cells]
        table = ax.table(cellText=cells, colLabels=headers, colWidths=widths, cellLoc="center", bbox=[0, 0, 1, 0.95])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        for (r, c), cell in table.get_celld().items():
            cell.set_edgecolor("#cccccc")
            cell.set_linewidth(0.5)
            if r == 0:
                cell.set_facecolor("#eeeeee")
                cell.set_text_props(weight="bold")
        save(fig, f"{stem}_benchmark_summary.png")


def source_notes(data: dict[str, Any], hashes: dict[str, str]) -> str:
    """Produce per-output traceability and exact, unfilled provenance gaps."""
    lines = ["# Benchmark figure sources", "", "Generated solely from existing JSON records; no benchmarks rerun.", "",
             "## Selection and interpretation", "",
             "- Detector cohort: September 16 09:32–09:34 UTC forward-pass runs paired by model SHA-256 with edge640 accuracy records. Earlier isolated YuNet and RetinaFace latency-only records are excluded: no paired RetinaFace recall exists. SFace is an embedder, not a detector.",
             "- Resolution cohort: in320/in480/in640 accuracy records paired with September 16 15:24 UTC speed runs. The separate edge640 cohort is not merged with this sweep.",
             "- Virtual camera: all seven fix2 OBS cases; historical base/fix1 and null-sink runs are excluded to avoid mixing publisher revisions. Exact config.label values retained.",
             "- Recall@0.5 means confidence threshold 0.5, with matching IoU 0.5. Small means ground-truth height below 32 px. These are not official WIDER AP values.",
             "- No normalization, interpolation, estimates, recomputed FPS, error bars, or statistical significance claims. CSVs retain JSON precision; PNG tables round only for display.",
             "- Accuracy provider is not recorded in JSON. Current accuracy harness explicitly uses CPU for SCRFD and the OpenCV YuNet adapter; this is code context, not saved runtime evidence.",
             "- Virtual-camera provider is a preference (cpu/gpu/none), not a recorded active provider. Model identity, hash, resolved provider and resolved input size are missing; config.input_size is null. Current harness refers to SCRFD-2.5g; do not retroactively fill run metadata from current code.",
             "- Virtual-camera unique_fps measures newly processed frames at the publisher, not independently observed consumer delivery. Processing latency excludes separate capture and consumer costs. GPU/CPU configurations may resolve different detector input sizes.", "",
             "## Discrepancies and legacy report audit", "",
             "- Detector chart CSV agrees exactly with raw JSON. Resolution CSV FPS is rounded to one decimal; generated plots use raw mean_fps. Confidence-0.5 recall columns agree exactly.",
             "- EXP-006 describes the resolution sweep as pending in its status/results even though its sweep section and raw artifacts exist. Historical text is preserved.",
             "- perf-report/PERFORMANCE_REPORT.md sections 2/3 use rounded results.json stage/scenario values. Its section 8.5 post-fix measurements (0.46 ms capture and 47.7/20.9/16.9 ms processing) are absent from results.json. They are not used in these figures.",
             "- perf-report is an older YuNet stage/serial-pipeline experiment; its implied FPS is not fix2 SCRFD unique FPS. Comparing them as the same measurement would be invalid.",
             "- Artifact environment records Intel Family 6 Model 158, while perf-report labels its CPU i7-7700 (Family 6 Model 158 is not a verified CPU SKU here). Charts preserve artifact identifiers; no CPU marketing name or GPU model is inferred.",
             "- Workspace is a release folder without .git; source-record repository commits are retained, but live Git status cannot be checked.", ""]
    for group, outputs, fields in (
        ("detector", OUTPUTS[:2] + OUTPUTS[4:6], "results_by_confidence[confidence=0.5]: recall, precision, recall_by_size.small.recall; latency: mean_ms, active_provider; model.files[].sha256"),
        ("resolution", [OUTPUTS[2]], "model_input_size; results_by_confidence[confidence=0.5].recall and recall_by_size.small.recall; speed mean_fps, input_shape, active_provider"),
        ("vcam", [OUTPUTS[3]] + OUTPUTS[6:8], "config.label/provider/method/fps; result.unique_fps/processing_ms_mean/processing_ms_p95"),
    ):
        lines += [f"## Outputs: {', '.join(outputs)}", "", f"Data columns: {fields}.", "", "Source artifacts:", ""]
        for name in data["groups"][group]:
            r = data["records"][name]
            metadata = {k: r.get(k, "not recorded") for k in ("run_id", "recorded_at_utc", "environment", "repository", "model", "model_label", "active_provider", "resolved_providers", "input_shape", "model_input_size", "max_edge", "config", "limitations")}
            lines += [f"### `{name}`", "", f"Artifact SHA-256: `{hashes[name]}`", "", "```json", json.dumps(metadata, indent=2, ensure_ascii=False), "```", ""]
    lines += ["## Regeneration and preservation", "", "```powershell", ".\\.venv\\Scripts\\python.exe scripts/generate_report_benchmarks.py", "# To explicitly replace only the generated report outputs:", ".\\.venv\\Scripts\\python.exe scripts/generate_report_benchmarks.py --replace-generated", "```", "",
              "Requires matplotlib. Source folders and perf-report files are hashed before/after generation. validation.json lists preserved source hashes, exact plotting data, output hashes and PNG dimensions/DPI. Existing report outputs are refused by default. Rendering is deterministic within the same matplotlib/font/runtime versions.", ""]
    return "\n".join(lines)


def main() -> int:
    """Generate figures after checking evidence and output safety."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace-generated", action="store_true")
    args = parser.parse_args()
    output = ROOT / "artifacts/report_figures"
    existing = [name for name in OUTPUTS if (output / name).exists()]
    if existing and not args.replace_generated:
        parser.error(f"Report outputs already exist: {existing}. Use --replace-generated explicitly.")
    sources = sorted([* (ROOT / "artifacts/benchmarks").glob("*.json"),
                      * (ROOT / "artifacts/charts").glob("*"),
                      ROOT / "perf-report/results.json", ROOT / "perf-report/PERFORMANCE_REPORT.md"])
    before = {p.relative_to(ROOT).as_posix(): digest(p) for p in sources if p.is_file()}
    data = load_data(ROOT)
    output.mkdir(parents=True, exist_ok=True)
    render(data, output)
    (output / "BENCHMARK_SOURCES.md").write_text(source_notes(data, before), encoding="utf-8")
    after = {name: digest(ROOT / name) for name in before}
    if before != after:
        raise RuntimeError("Benchmark evidence changed during generation")
    from PIL import Image
    images = {}
    for name in OUTPUTS:
        if name.endswith(".png"):
            with Image.open(output / name) as im:
                im.verify()
            with Image.open(output / name) as im:
                dpi = im.info.get("dpi", (0, 0))
                if not all(abs(v - 300) < 0.1 for v in dpi):
                    raise RuntimeError(f"Unexpected DPI for {name}: {dpi}")
                images[name] = {"pixels": list(im.size), "dpi": list(dpi)}
    for stem, expected in (("detector", data["detectors"]), ("virtual_camera", data["vcam"])):
        with (output / f"{stem}_benchmark_summary.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))[1:]
        if rows != [[str(v) for v in row] for row in expected]:
            raise RuntimeError("Exported CSV differs from source values")
    validation = {"sources_unchanged": before == after, "source_sha256": before,
                  "benchmarks_rerun": False, "plot_data": {k: data[k] for k in ("detectors", "resolution", "vcam")},
                  "png_validation": images, "outputs_sha256": {n: digest(output / n) for n in OUTPUTS if n != "validation.json"}}
    (output / "validation.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(OUTPUTS)} files; {len(data['records'])} JSON sources; {len(before)} source files unchanged.")
    print("Missing: saved active accuracy/virtual-camera providers, virtual-camera model hash/resolved input size, GPU model.")
    print("Discrepancies: legacy pending status; rounded CSV FPS; post-fix perf-report values absent from results.json. See BENCHMARK_SOURCES.md.")
    print("Benchmarks rerun: no. PNGs: 300 DPI. CSVs verified against parsed JSON.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
