import csv

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from ..resultFiles.analysisVesselFolder import analysisVesselFolder
from ..resultFiles.loadAnalysisResults import loadAnalysisResults


APPROACH_ORDER = [
    "FullWP10",
    "FullWP10_TimeCutoff",
    "FullWP50",
    "FullWP50_TimeCutoff",
    "FullWP100",
    "FullWP100_TimeCutoff",
    "RandomSearch",
    "IncWP_KP",
    "IncWP_Unst",
    "IncWP_Prox",
    "IncWP_Rnd",
    "IncWP_K2Means",
    "IncWP_K3Means",
    "IncWP_K5Means",
]


COLORS = {
    "FullWP10": (0.00, 0.60, 0.00),
    "FullWP50": (0.00, 0.40, 0.00),
    "FullWP100": (0.00, 0.25, 0.00),
    "FullWP10_TimeCutoff": (0.30, 0.75, 0.30),
    "FullWP50_TimeCutoff": (0.30, 0.60, 0.30),
    "FullWP100_TimeCutoff": (0.30, 0.45, 0.30),
    "RandomSearch": (0.49, 0.18, 0.56),
    "IncWP_KP": (0.93, 0.79, 0.00),
    "IncWP_Unst": (0.00, 0.00, 0.55),
    "IncWP_Prox": (0.30, 0.75, 0.93),
    "IncWP_Rnd": (0.72, 0.50, 0.85),
    "IncWP_K2Means": (1.00, 0.40, 0.20),
    "IncWP_K3Means": (0.85, 0.00, 0.00),
    "IncWP_K5Means": (0.55, 0.00, 0.00),
}


PLOT_NAMES = {
    "FullWP10": "FullWP10",
    "FullWP50": "FullWP50",
    "FullWP100": "FullWP100",
    "FullWP10_TimeCutoff": "FullWP10-TimeCutoff",
    "FullWP50_TimeCutoff": "FullWP50-TimeCutoff",
    "FullWP100_TimeCutoff": "FullWP100-TimeCutoff",
    "RandomSearch": "RandomSearch",
    "IncWP_KP": "IncWP-KP",
    "IncWP_Unst": "IncWP-Unst",
    "IncWP_Prox": "IncWP-Prox",
    "IncWP_Rnd": "IncWP-Rnd",
    "IncWP_K2Means": "IncWP-K2Means",
    "IncWP_K3Means": "IncWP-K3Means",
    "IncWP_K5Means": "IncWP-K5Means",
}


LATEX_NAMES = {
    "FullWP10": r"\texttt{FullWP10}",
    "FullWP50": r"\texttt{FullWP50}",
    "FullWP100": r"\texttt{FullWP100}",
    "FullWP10_TimeCutoff": r"\texttt{FullWP10}_{TimeCutoff}",
    "FullWP50_TimeCutoff": r"\texttt{FullWP50}_{TimeCutoff}",
    "FullWP100_TimeCutoff": r"\texttt{FullWP100}_{TimeCutoff}",
    "RandomSearch": r"\RandomSearch",
    "IncWP_KP": r"\KneeSel",
    "IncWP_Unst": r"\MaxInstabilitySel",
    "IncWP_Prox": r"\MinDiffWP",
    "IncWP_Rnd": r"\RandomSel",
    "IncWP_K2Means": r"\texttt{IncWP-K2Means}",
    "IncWP_K3Means": r"\texttt{IncWP-K3Means}",
    "IncWP_K5Means": r"\texttt{IncWP-K5Means}",
}


VESSEL_NAMES = {
    "remus100": r"\resmus",
    "nspauv": r"\nspauv",
    "mariner": r"\mariner",
}


def displayCalculatedMetricsRelevant(vesselName, analysisPath):
    combined = loadAnalysisResults(analysisPath, vesselName, "combinedResults")
    final = loadAnalysisResults(analysisPath, vesselName, "finalResults")

    metrics = final["metrics"]
    experimentInfoMap = combined["experimentInfoMap"]
    waypointRangesMap = combined["waypointRangesMap"]
    approachSortedInfoMap = combined["approachSortedInfoMap"]

    approaches = [
        approach
        for approach in APPROACH_ORDER
        if approach in experimentInfoMap
    ]
    waypoints = sorted(metrics)

    baseFolder = analysisVesselFolder(analysisPath, vesselName)
    hvFolder = baseFolder / "plots" / "HV"
    timeFolder = baseFolder / "plots" / "Time"
    distanceFolder = baseFolder / "plots" / "Distance"

    for folder in (hvFolder, timeFolder, distanceFolder):
        folder.mkdir(parents=True, exist_ok=True)

    writeHVReferencePoints(
        hvFolder,
        vesselName,
        waypoints,
        waypointRangesMap,
        metrics,
    )
    plotHypervolume(hvFolder, metrics, waypoints, approaches)
    plotTime(timeFolder, metrics, waypoints, approaches)
    plotClassHeatmap(
        distanceFolder,
        approachSortedInfoMap,
        waypoints,
        approaches,
    )
    plotFirstOccurrenceHeatmap(
        timeFolder,
        approachSortedInfoMap,
        waypoints,
        approaches,
    )
    writeTimeTables(
        timeFolder,
        vesselName,
        metrics,
        waypoints,
        approaches,
    )
    writeStatisticalTables(
        hvFolder,
        vesselName,
        metrics,
        waypoints,
        approaches,
    )


def writeHVReferencePoints(
    folder,
    vesselName,
    waypoints,
    waypointRangesMap,
    metrics,
):
    rows = []

    for waypoint in waypoints:
        ranges = np.asarray(waypointRangesMap[waypoint])
        reference = np.asarray([-ranges[2], ranges[4]])
        offset = np.asarray([-ranges[2], 0.0])
        original = np.asarray([0.0, ranges[4]])
        source = "Reconstructed from combinedResults"

        for approach, values in metrics[waypoint].items():
            if approach == "StatisticalComparisonResults":
                continue
            if "HVReferencePoint" not in values:
                continue

            reference = np.asarray(values["HVReferencePoint"])
            offset = np.asarray(values["HVObjectiveOffset"])
            original = np.asarray(values["HVOriginalReferencePoint"])
            source = "Recorded during HV calculation"
            break

        rows.append(
            [
                vesselName,
                waypoint,
                reference[0],
                reference[1],
                offset[0],
                original[0],
                original[1],
                source,
            ]
        )

    header = [
        "CaseStudy",
        "Waypoint",
        "HVReferenceF1",
        "HVReferenceF2",
        "FirstObjectiveOffset",
        "OriginalReferenceF1",
        "OriginalReferenceF2",
        "ReferenceSource",
    ]

    with (folder / "HVReferencePoints.csv").open(
        "w",
        newline="",
        encoding="utf-8",
    ) as output:
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerows(rows)

    lines = [
        "% r1 and r2 are passed to hypervolume after adding the first-objective offset.",
        "% See HVReferencePoints.csv for original coordinates and provenance.",
        r"\begin{tabular}{llrrr}",
        r"\hline",
        r"Case study & Waypoint & $r_1$ & $r_2$ & First-objective offset \\",
        r"\hline",
    ]

    for row in rows:
        lines.append(
            f"{row[0]} & {row[1]} & {row[2]:.10g} & "
            f"{row[3]:.10g} & {row[4]:.10g} \\\\"
        )

    lines.extend([r"\hline", r"\end{tabular}"])
    (folder / "HVReferencePoints.tex").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def plotHypervolume(folder, metrics, waypoints, approaches):
    figure, axes = waypointFigure(len(waypoints))
    handles = []

    for axis, waypoint in zip(axes, waypoints):
        for position, approach in enumerate(approaches, start=1):
            values = finite(metrics[waypoint][approach]["HV"])
            drawBox(axis, values, position, COLORS[approach])

        axis.set_title(f"Waypoint {waypoint}", fontsize=16, weight="bold")
        axis.set_xticks([])
        axis.grid(axis="y", alpha=0.35)

    for approach in approaches:
        handles.append(
            Patch(
                facecolor=COLORS[approach],
                alpha=0.45,
                label=PLOT_NAMES[approach],
            )
        )

    figure.supylabel("Hypervolume", fontsize=18, weight="bold")
    addLegend(figure, handles)
    saveFigure(figure, folder / "boxPlotHV.png")


def plotTime(folder, metrics, waypoints, approaches):
    figure, axes = waypointFigure(len(waypoints))
    totals = {approach: None for approach in approaches}
    waypointTimes = {}
    handles = []

    for axis, waypoint in zip(axes, waypoints):
        waypointTimes[waypoint] = {}

        for position, approach in enumerate(approaches, start=1):
            values = endTimes(metrics[waypoint][approach]) / 60.0
            waypointTimes[waypoint][approach] = values
            drawBox(axis, values, position, COLORS[approach])

            if approach.startswith("FullWP"):
                totals[approach] = values
            elif totals[approach] is None:
                totals[approach] = values.copy()
            else:
                totals[approach] = addRuns(totals[approach], values)
            totals[approach] = recordedTotalTime(metrics[waypoint][approach], totals[approach])

        axis.set_title(f"Waypoint {waypoint}", fontsize=16, weight="bold")
        axis.set_xticks([])
        axis.grid(axis="y", alpha=0.35)

    for approach in approaches:
        handles.append(
            Patch(
                facecolor=COLORS[approach],
                alpha=0.45,
                label=PLOT_NAMES[approach],
            )
        )

    figure.supylabel("Time in min", fontsize=18, weight="bold")
    addLegend(figure, handles)
    saveFigure(figure, folder / "boxPlotTimeWP.png")

    for waypoint in waypoints:
        waypointFigureSingle, waypointAxis = plt.subplots(figsize=(16, 7))

        for position, approach in enumerate(approaches, start=1):
            drawBox(
                waypointAxis,
                waypointTimes[waypoint][approach],
                position,
                COLORS[approach],
            )

        formatApproachAxis(waypointAxis, approaches)
        waypointAxis.set_ylabel("Time in min", fontsize=18, weight="bold")
        waypointAxis.set_title(
            f"Waypoint {waypoint}",
            fontsize=16,
            weight="bold",
        )
        saveFigure(
            waypointFigureSingle,
            folder / f"boxPlotTimeUsage-WP{waypoint}.png",
        )

    totalFigure, totalAxis = plt.subplots(figsize=(16, 7))
    for position, approach in enumerate(approaches, start=1):
        drawBox(
            totalAxis,
            finite(totals[approach]),
            position,
            COLORS[approach],
        )

    totalAxis.set_ylabel("Time in min", fontsize=18, weight="bold")
    totalAxis.set_xticks([])
    totalAxis.grid(axis="y", alpha=0.35)
    addLegend(totalFigure, handles)
    saveFigure(totalFigure, folder / "boxPlotTimeAll.png")

    accumulatedFigure, accumulatedAxis = plt.subplots(figsize=(16, 7))
    for position, approach in enumerate(approaches, start=1):
        drawBox(
            accumulatedAxis,
            finite(totals[approach]),
            position,
            COLORS[approach],
        )

    formatApproachAxis(accumulatedAxis, approaches)
    accumulatedAxis.set_ylabel("Time in min", fontsize=18, weight="bold")
    saveFigure(
        accumulatedFigure,
        folder / "boxPlotTimeUsage-accumulated.png",
    )


def plotClassHeatmap(
    folder,
    approachSortedInfoMap,
    waypoints,
    approaches,
):
    categories = ["Missing", "Unstable", "Stable"]
    values = np.full((len(waypoints), len(approaches) * 3), np.nan)

    for row, waypoint in enumerate(waypoints):
        for column, approach in enumerate(approaches):
            counts = np.zeros(3, dtype=float)

            for experiment in approachSortedInfoMap[approach][
                waypoint
            ].values():
                classes = np.asarray(experiment["classes"], dtype=str)
                counts[0] += np.sum(classes == "missing")
                counts[1] += np.sum(classes == "unstable")
                counts[2] += np.sum(classes == "stable")

            total = np.sum(counts)
            if total:
                percentages = counts / total * 100
                percentages[percentages == 0] = np.nan
                values[row, column * 3 : column * 3 + 3] = percentages

    labels = [
        category
        for approach in approaches
        for category in categories
    ]
    groupLabels = [PLOT_NAMES[approach] for approach in approaches]
    drawHeatmap(
        values,
        waypoints,
        labels,
        groupLabels,
        3,
        "% of all individuals",
        folder / "Heatmap_distance.png",
    )


def plotFirstOccurrenceHeatmap(
    folder,
    approachSortedInfoMap,
    waypoints,
    approaches,
):
    categories = ["Missing", "Unstable"]
    values = np.full((len(waypoints), len(approaches) * 2), np.nan)

    for row, waypoint in enumerate(waypoints):
        for column, approach in enumerate(approaches):
            occurrences = {category.lower(): [] for category in categories}
            experiments = approachSortedInfoMap[approach][waypoint]

            for experiment in experiments.values():
                classes = np.asarray(experiment["classes"], dtype=str)
                timestamps = np.asarray(experiment["timestamp"], dtype=float)
                timestamps = timestamps.reshape(-1)
                if len(timestamps) == 0:
                    continue
                timestamps = timestamps / 60.0

                for category in occurrences:
                    selected = timestamps[classes == category]
                    if len(selected):
                        occurrences[category].append(np.min(selected))

            for categoryIndex, category in enumerate(occurrences):
                if occurrences[category]:
                    values[row, column * 2 + categoryIndex] = np.mean(
                        occurrences[category]
                    )

    labels = [
        category
        for approach in approaches
        for category in categories
    ]
    groupLabels = [PLOT_NAMES[approach] for approach in approaches]
    drawHeatmap(
        values,
        waypoints,
        labels,
        groupLabels,
        2,
        "Time in min",
        folder / "Heatmap_minTime.png",
    )


def drawHeatmap(
    values,
    waypoints,
    labels,
    groupLabels,
    groupSize,
    colorbarLabel,
    filename,
):
    width = max(14, len(labels) * 0.9)
    figure, axis = plt.subplots(figsize=(width, 7))
    image = axis.imshow(values, aspect="auto", cmap="Blues")

    axis.set_yticks(range(len(waypoints)), [f"Waypoint {w}" for w in waypoints])
    axis.set_xticks(range(len(labels)), labels, rotation=90)

    for group, label in enumerate(groupLabels):
        center = group * groupSize + (groupSize - 1) / 2
        axis.text(
            center,
            -0.9,
            label,
            ha="center",
            va="bottom",
            fontsize=11,
            weight="bold",
        )

    for row in range(values.shape[0]):
        for column in range(values.shape[1]):
            value = values[row, column]
            if np.isfinite(value):
                axis.text(
                    column,
                    row,
                    f"{value:.1f}",
                    ha="center",
                    va="center",
                    color="white" if value > np.nanmax(values) / 2 else "black",
                    fontsize=9,
                )

    colorbar = figure.colorbar(image, ax=axis)
    colorbar.set_label(colorbarLabel, fontsize=14, weight="bold")
    figure.tight_layout()
    saveFigure(figure, filename)


def writeTimeTables(folder, vesselName, metrics, waypoints, approaches):
    vessel = VESSEL_NAMES.get(vesselName, vesselName)
    totals = {}

    lines = [
        r"\begin{tabular}{c l c c c}",
        r"\toprule",
        r"Waypoint & Approach & Max Time & Min Time & Average Time \\",
    ]

    perWaypoint = {approach: [] for approach in approaches}

    for waypoint in waypoints:
        lines.append(r"\midrule")

        for index, approach in enumerate(approaches):
            values = endTimes(metrics[waypoint][approach])
            waypointCell = (
                rf"\multirow{{{len(approaches)}}}{{*}}{{{waypoint}}}"
                if index == 0
                else ""
            )
            lines.append(
                f"{waypointCell} & {LATEX_NAMES[approach]} & "
                f"{np.max(values):.0f} & {np.min(values):.0f} & "
                f"{np.mean(values):.0f} \\\\"
            )
            perWaypoint[approach].append(round(np.mean(values) / 60.0))

            if approach.startswith("FullWP"):
                totals[approach] = values / 60.0
            elif approach not in totals:
                totals[approach] = values / 60.0
            else:
                totals[approach] = addRuns(totals[approach], values / 60.0)
            totals[approach] = recordedTotalTime(metrics[waypoint][approach], totals[approach])

    lines.extend([r"\bottomrule", r"\end{tabular}"])
    (folder / "timeUsage_results_table.tex").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    accumulated = []
    for index, approach in enumerate(approaches):
        prefix = (
            rf"\multirow{{{len(approaches)}}}{{4em}}{{{vessel}}}"
            if index == 0
            else "&"
        )
        values = totals[approach]
        accumulated.append(
            f"{prefix} & {LATEX_NAMES[approach]} & {np.max(values):.0f} & "
            f"{np.min(values):.0f} & {np.mean(values):.0f}"
            + (r" \\" if index + 1 < len(approaches) else "")
        )

    (folder / "timeUsage_results_table_accumluated.tex").write_text(
        "\n".join(accumulated) + "\n",
        encoding="utf-8",
    )

    waypointLines = []
    for index, approach in enumerate(approaches):
        prefix = (
            rf"\multirow{{{len(approaches)}}}{{4em}}{{{vessel}}}"
            if index == 0
            else "&"
        )
        values = " & ".join(str(value) for value in perWaypoint[approach])
        total = round(np.mean(totals[approach]))
        waypointLines.append(
            f"{prefix} & {LATEX_NAMES[approach]} & {values} & {total}"
            + (r" \\" if index + 1 < len(approaches) else "")
        )

    (folder / "timeUsage_per_wpt.tex").write_text(
        "\n".join(waypointLines) + "\n",
        encoding="utf-8",
    )


def writeStatisticalTables(
    folder,
    vesselName,
    metrics,
    waypoints,
    approaches,
):
    if "RandomSearch" in approaches:
        comparisons = [
            approach
            for approach in approaches
            if approach != "RandomSearch"
        ]
        writeStatisticalTable(
            folder / "StatisticalTestsRandom.tex",
            vesselName,
            "RandomSearch",
            comparisons,
            metrics,
            waypoints,
        )

    fullTables = []
    for approach in approaches:
        if not approach.startswith("FullWP"):
            continue

        filename = folder / f"StatisticalTests{approach}set.tex"
        writeStatisticalTable(
            filename,
            vesselName,
            approach,
            [other for other in approaches if other != approach],
            metrics,
            waypoints,
        )
        fullTables.append(filename.read_text(encoding="utf-8").strip())

    tableSeparator = " " + "\\\\" + "\n"
    (folder / "StatisticalTestsFullWPset.tex").write_text(
        tableSeparator.join(fullTables) + "\n",
        encoding="utf-8",
    )

    incremental = [
        approach for approach in approaches if approach.startswith("IncWP")
    ]
    pairs = []
    for leftIndex, left in enumerate(incremental):
        for right in incremental[leftIndex + 1 :]:
            pairs.append((left, right))

    writeComparisonPairs(
        folder / "StatisticalTestsApproaches.tex",
        vesselName,
        pairs,
        metrics,
        waypoints,
    )


def writeStatisticalTable(
    filename,
    vesselName,
    left,
    rightApproaches,
    metrics,
    waypoints,
):
    pairs = [(left, right) for right in rightApproaches]
    writeComparisonPairs(
        filename,
        vesselName,
        pairs,
        metrics,
        waypoints,
    )


def writeComparisonPairs(
    filename,
    vesselName,
    pairs,
    metrics,
    waypoints,
):
    vessel = VESSEL_NAMES.get(vesselName, vesselName)
    lines = []

    for row, (left, right) in enumerate(pairs):
        prefix = (
            rf"\multirow{{{len(pairs)}}}{{4em}}{{{vessel}}}"
            if row == 0
            else "&"
        )
        cells = [prefix, LATEX_NAMES[left], LATEX_NAMES[right]]

        for waypoint in waypoints:
            pvalue, effect, winner = findComparison(
                metrics[waypoint]["StatisticalComparisonResults"],
                left,
                right,
            )
            cells.append(comparisonSymbol(left, right, pvalue, effect, winner))

        lines.append(
            " & ".join(cells)
            + (r" \\" if row + 1 < len(pairs) else "")
        )

    filename.write_text("\n".join(lines) + "\n", encoding="utf-8")


def findComparison(comparisons, left, right):
    for comparison in np.asarray(comparisons, dtype=str)[1:]:
        if comparison[0] == left and comparison[1] == right:
            return float(comparison[2]), float(comparison[3]), comparison[4]
        if comparison[0] == right and comparison[1] == left:
            return float(comparison[2]), 1.0 - float(comparison[3]), comparison[4]

    raise KeyError(f"No statistical comparison for {left} and {right}.")


def comparisonSymbol(left, right, pvalue, effect, winner):
    if not np.isfinite(pvalue) or winner == "ND":
        return r"\noDifference"

    if winner == left:
        symbol = r"\leftarrowapproach"
    elif winner == right:
        symbol = r"\rightarrowapproach"
    else:
        return r"\noDifference"

    distance = max(effect, 1.0 - effect)
    if distance < 0.56:
        strength = r"\Negligible"
    elif distance < 0.64:
        strength = r"\SmallEffect"
    elif distance < 0.71:
        strength = r"\MediumEffect"
    else:
        strength = r"\LargeEffect"

    return symbol + strength


def waypointFigure(numberOfWaypoints):
    columns = 3
    rows = int(np.ceil(numberOfWaypoints / columns))
    figure, axes = plt.subplots(
        rows,
        columns,
        figsize=(24, max(8, rows * 6)),
        squeeze=False,
    )
    axes = axes.reshape(-1)

    for axis in axes[numberOfWaypoints:]:
        axis.remove()

    return figure, axes[:numberOfWaypoints]


def drawBox(axis, values, position, color):
    values = finite(values)
    if len(values) == 0:
        return

    box = axis.boxplot(
        values,
        positions=[position],
        widths=0.7,
        patch_artist=True,
        manage_ticks=False,
    )

    box["boxes"][0].set(facecolor=color, edgecolor=color, alpha=0.45, linewidth=2)
    for line in box["whiskers"] + box["caps"] + box["medians"]:
        line.set(color=color, linewidth=2)
    for point in box["fliers"]:
        point.set(marker="o", markerfacecolor=color, markeredgecolor=color)


def addLegend(figure, handles):
    figure.legend(
        handles=handles,
        loc="lower center",
        ncol=min(4, len(handles)),
        frameon=False,
        fontsize=13,
    )
    figure.subplots_adjust(bottom=0.15, hspace=0.32)


def formatApproachAxis(axis, approaches):
    positions = np.arange(1, len(approaches) + 1)
    axis.set_xticks(
        positions,
        [PLOT_NAMES[approach] for approach in approaches],
        rotation=30,
        ha="right",
    )
    axis.set_xlim(0.5, len(approaches) + 0.5)
    axis.grid(axis="y", alpha=0.35)


def saveFigure(figure, filename):
    figure.savefig(filename, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def finite(values):
    values = np.asarray(values, dtype=float).reshape(-1)
    return values[np.isfinite(values)]


def recordedTotalTime(approachMetrics, accumulatedMinutes):
    recorded = approachMetrics["wayPointTimeInfo"].get("fullSearchTimes")
    if recorded is None:
        return accumulatedMinutes
    return np.where(np.isfinite(recorded), recorded / 60.0, accumulatedMinutes)


def endTimes(approachMetrics):
    values = approachMetrics["wayPointTimeInfo"]["approachTimeExperiments"]
    return finite(values)


def addRuns(first, second):
    count = min(len(first), len(second))
    return np.asarray(first[:count]) + np.asarray(second[:count])
