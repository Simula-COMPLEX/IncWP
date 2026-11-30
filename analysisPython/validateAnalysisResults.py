import argparse
from itertools import combinations
from pathlib import Path

import h5py
import numpy as np
from scipy.stats import PermutationMethod, mannwhitneyu

from .loadExperimentsStatus import loadExperimentsStatus
from .resultFiles.loadAnalysisResults import loadAnalysisResults


class ValidationReport:
    def __init__(self):
        self.passed = []
        self.failed = []
        self.notChecked = []

    def check(self, condition, message):
        if condition:
            self.passed.append(message)
        else:
            self.failed.append(message)

    def skip(self, message):
        self.notChecked.append(message)

    def text(self):
        lines = []
        lines.extend(section("FAILED", self.failed))
        lines.extend(section("PASSED", self.passed))
        lines.extend(section("NOT CHECKED", self.notChecked))
        lines.append("")
        lines.append(
            "RESULT: " + ("FAIL" if self.failed else "PASS WITH LIMITATIONS")
        )
        return "\n".join(lines) + "\n"


def section(title, messages):
    lines = ["", title]
    if not messages:
        lines.append("- none")
    else:
        lines.extend(f"- {message}" for message in messages)
    return lines


def validateAnalysisResults(
    vesselName,
    exportPath,
    analysisPath,
    requirePlots=True,
):
    exportPath = Path(exportPath)
    analysisPath = Path(analysisPath)
    report = ValidationReport()

    validateInputFiles(vesselName, exportPath, report)

    try:
        combined = loadAnalysisResults(
            analysisPath,
            vesselName,
            "combinedResults",
        )
        final = loadAnalysisResults(
            analysisPath,
            vesselName,
            "finalResults",
        )
    except FileNotFoundError as error:
        report.failed.append(f"Missing Python analysis output: {error.filename}")
        return finishReport(report, analysisPath, vesselName)

    validateApproaches(vesselName, combined, report)
    validateMetrics(combined, final, report)

    if requirePlots:
        validateOutputFiles(
            analysisPath,
            vesselName,
            combined["experimentInfoMap"],
            report,
        )

    report.skip(
        "Exact agreement with the saved MATLAB finalResults.mat. "
        "That file contains MATLAB containers.Map objects and has not been "
        "converted into a plain numerical reference table."
    )
    report.skip(
        "Visual identity with MATLAB figures. The script checks that every "
        "expected figure is produced, not pixel-for-pixel rendering."
    )
    report.skip(
        "Exact hypervolume values. MATLAB and Python both use 10,000 random "
        "points, so values vary unless the same samples are supplied."
    )

    return finishReport(report, analysisPath, vesselName)


def validateInputFiles(vesselName, exportPath, report):
    selected = loadExperimentsStatus(vesselName)
    checked = 0

    for approach, experimentNumbers in selected.items():
        if "_TimeCutoff" in approach:
            continue

        for experimentNumber in experimentNumbers:
            filename = (
                exportPath
                / vesselName
                / approach
                / f"experiment-{experimentNumber}.h5"
            )

            if not filename.is_file():
                report.failed.append(f"Missing Python input: {filename}")
                continue

            checked += 1
            validateInputFile(filename, approach, experimentNumber, report)

    report.check(checked > 0, f"Checked {checked} Python input files")


def validateInputFile(filename, approach, experimentNumber, report):
    label = f"{approach} experiment {experimentNumber}"

    try:
        with h5py.File(filename, "r") as source:
            pythonWaypoints = bool(
                source.attrs.get("pythonProcessedWaypoints", False)
            )
            hasMetadata = (
                "pointDimension" in source.attrs
                and "numWaypoints" in source.attrs
                and "referenceWaypoints" in source
            )
            report.check(hasMetadata, f"{label}: input metadata is complete")

            if "waypoints" not in source:
                report.failed.append(
                    f"{label}: no processed waypoint arrays in {filename}"
                )
                return

            expected = set(
                range(
                    2,
                    int(
                        np.asarray(source.attrs["numWaypoints"])
                        .reshape(-1)[0]
                    )
                    + 2,
                )
            )
            actual = {int(name) for name in source["waypoints"]}
            report.check(
                actual == expected,
                f"{label}: contains every expected waypoint",
            )

            for waypointName, waypoint in source["waypoints"].items():
                validateWaypointInput(
                    waypoint,
                    f"{label}, waypoint {waypointName}",
                    pythonWaypoints,
                    report,
                )
    except OSError as error:
        report.failed.append(f"Cannot read {filename}: {error}")


def validateWaypointInput(waypoint, label, pythonWaypoints, report):
    required = {
        "decisions",
        "objectives",
        "constraints",
        "timestamps",
    }
    missing = sorted(required - set(waypoint))
    if missing:
        report.failed.append(f"{label}: missing arrays {', '.join(missing)}")
        return

    candidateAxis = 0 if pythonWaypoints else -1
    candidates = waypoint["decisions"].shape[candidateAxis]
    objectives = waypoint["objectives"].shape[candidateAxis]
    constraints = waypoint["constraints"].shape[candidateAxis]
    timestamps = np.asarray(waypoint["timestamps"][:]).size

    report.check(
        candidates == objectives == constraints == timestamps,
        f"{label}: candidates, objectives, constraints and timestamps align",
    )

    if "classes" in waypoint:
        report.check(
            waypoint["classes"].shape[0] == candidates,
            f"{label}: classifications align with candidates",
        )

    if "angleOffsets" in waypoint:
        offsets = np.asarray(waypoint["angleOffsets"][:]).reshape(-1)
        validOffsets = (
            len(offsets) == candidates + 1
            and offsets[0] == 0
            and np.all(np.diff(offsets) >= 0)
        )
        report.check(validOffsets, f"{label}: angle offsets are valid")


def validateApproaches(vesselName, combined, report):
    selected = loadExperimentsStatus(vesselName)
    actual = combined["experimentInfoMap"]
    incrementalNumbers = set().union(
        *(
            set(numbers)
            for approach, numbers in selected.items()
            if approach.lower().startswith("incwp") and numbers
        )
    )

    for approach, experimentNumbers in selected.items():
        if not experimentNumbers:
            report.skip(f"{approach}: no experiments selected")
            continue

        report.check(
            approach in actual,
            f"{approach}: present in combined Python results",
        )
        if approach in actual:
            expectedNumbers = list(experimentNumbers)
            if approach.endswith("_TimeCutoff"):
                expectedNumbers = sorted(
                    set(experimentNumbers) & incrementalNumbers
                )

            report.check(
                list(actual[approach]) == expectedNumbers,
                f"{approach}: experiment numbers match configuration",
            )


def validateMetrics(combined, final, report):
    metrics = final["metrics"]
    experimentInfoMap = combined["experimentInfoMap"]
    approachSortedInfoMap = combined["approachSortedInfoMap"]
    waypointRangesMap = combined["waypointRangesMap"]
    approaches = sorted(experimentInfoMap)

    report.check(bool(metrics), "Final metrics contain waypoints")

    for waypoint in sorted(metrics):
        waypointMetrics = metrics[waypoint]
        report.check(
            set(approaches).issubset(waypointMetrics),
            f"Waypoint {waypoint}: every configured approach has metrics",
        )

        for approach in approaches:
            if approach not in waypointMetrics:
                continue

            values = waypointMetrics[approach]
            validateClassification(
                waypoint,
                approach,
                values,
                approachSortedInfoMap,
                experimentInfoMap,
                report,
            )
            validateTiming(
                waypoint,
                approach,
                values,
                approachSortedInfoMap,
                experimentInfoMap,
                report,
            )
            validateHypervolume(
                waypoint,
                approach,
                values,
                approachSortedInfoMap,
                experimentInfoMap,
                waypointRangesMap,
                report,
            )

        validateStatisticalComparisons(
            waypoint,
            waypointMetrics,
            approaches,
            report,
        )


def validateClassification(
    waypoint,
    approach,
    values,
    approachSortedInfoMap,
    experimentInfoMap,
    report,
):
    saved = np.asarray(values["classificationCounts"], dtype=int)
    expected = np.zeros(3, dtype=int)
    names = ["missing", "unstable", "stable"]

    for number in experimentInfoMap[approach]:
        classes = np.asarray(
            approachSortedInfoMap[approach][waypoint][number]["classes"],
            dtype=str,
        )

        if approach.startswith("FullWP"):
            missingEarlier = np.zeros(len(classes), dtype=bool)
            for previousWaypoint in range(2, waypoint):
                previous = approachSortedInfoMap[approach][previousWaypoint][
                    number
                ]
                missingEarlier |= (
                    np.asarray(previous["classes"], dtype=str) == "missing"
                )
            classes = classes[~missingEarlier]

        for index, name in enumerate(names):
            expected[index] += np.sum(classes == name)

    report.check(
        np.array_equal(saved, expected),
        f"Waypoint {waypoint}, {approach}: classification totals recompute",
    )


def validateTiming(
    waypoint,
    approach,
    values,
    approachSortedInfoMap,
    experimentInfoMap,
    report,
):
    saved = np.asarray(
        values["wayPointTimeInfo"]["approachTimeExperiments"],
        dtype=float,
    ).reshape(-1)
    expected = []

    for number in experimentInfoMap[approach]:
        run = approachSortedInfoMap[approach][waypoint][number]
        timestamps = np.asarray(run["timestamp"], dtype=float).reshape(-1)
        if "endTime" in run:
            expected.append(float(run["endTime"]))
        elif len(timestamps):
            expected.append(float(timestamps[-1]))
        else:
            expected.append(0.0)

    report.check(
        arraysClose(saved, expected),
        f"Waypoint {waypoint}, {approach}: timing values recompute",
    )


def validateHypervolume(
    waypoint,
    approach,
    values,
    approachSortedInfoMap,
    experimentInfoMap,
    waypointRangesMap,
    report,
):
    ranges = np.asarray(waypointRangesMap[waypoint], dtype=float)
    reference = np.asarray([-ranges[2], ranges[4]])
    expectedNumbers = []

    for number in experimentInfoMap[approach]:
        run = approachSortedInfoMap[approach][waypoint][number]
        objectives = np.asarray(run["objectives,"], dtype=float).copy()
        constraints = np.asarray(run["constraints"], dtype=float)

        if constraints.ndim == 1:
            constraints = constraints[:, None]

        objectives[:, 1] *= (
            (waypoint - 1) / (ord(str(waypoint)) - 1)
        )

        eligible = (
            np.all(np.isfinite(objectives), axis=1)
            & (np.abs(objectives[:, 0]) <= 1e8)
            & np.all(constraints <= 0, axis=1)
        )
        objectives = objectives[eligible]

        if len(objectives) == 0:
            continue

        if np.all(reference > 0) and np.all(np.isfinite(reference)):
            expectedNumbers.append(number)
        else:
            expectedNumbers.append(number)

    savedScores = np.asarray(values["HV"], dtype=float)
    savedNumbers = np.asarray(values["experimentNumbers"], dtype=int)

    report.check(
        np.array_equal(savedNumbers, np.asarray(expectedNumbers, dtype=int)),
        f"Waypoint {waypoint}, {approach}: HV experiment numbers recompute",
    )
    report.check(
        len(savedScores) == len(expectedNumbers)
        and np.all(
            np.isnan(savedScores)
            | ((savedScores >= 0.0) & (savedScores <= 1.0))
        ),
        f"Waypoint {waypoint}, {approach}: HV values use normalized range",
    )
    report.check(
        arraysClose(values["HVReferencePoint"], reference),
        f"Waypoint {waypoint}, {approach}: HV reference point is consistent",
    )


def validateStatisticalComparisons(
    waypoint,
    waypointMetrics,
    approaches,
    report,
):
    comparisonsSaved = np.asarray(
        waypointMetrics["StatisticalComparisonResults"],
        dtype=str,
    )[1:]
    expectedCount = len(approaches) * (len(approaches) - 1) // 2
    report.check(
        len(comparisonsSaved) == expectedCount,
        f"Waypoint {waypoint}: every approach pair has a statistical test",
    )

    savedByPair = {
        (row[0], row[1]): row
        for row in comparisonsSaved
    }

    for first, second in combinations(sorted(approaches), 2):
        row = savedByPair.get((first, second))
        if row is None:
            report.failed.append(
                f"Waypoint {waypoint}: missing statistics for {first}/{second}"
            )
            continue

        firstValues = finite(waypointMetrics[first]["HV"])
        secondValues = finite(waypointMetrics[second]["HV"])

        if len(firstValues) == 0 or len(secondValues) == 0:
            expectedPvalue = np.nan
            expectedA12 = np.nan
        else:
            method = "asymptotic"
            if (
                min(len(firstValues), len(secondValues)) < 10
                and len(firstValues) + len(secondValues) < 20
            ):
                if min(len(firstValues), len(secondValues)) == 1:
                    method = "exact"
                else:
                    method = PermutationMethod(n_resamples=np.inf)

            test = mannwhitneyu(
                firstValues,
                secondValues,
                alternative="two-sided",
                method=method,
                use_continuity=True,
            )
            expectedPvalue = test.pvalue
            expectedA12 = test.statistic / (
                len(firstValues) * len(secondValues)
            )

        report.check(
            scalarClose(float(row[2]), expectedPvalue)
            and scalarClose(float(row[3]), expectedA12),
            f"Waypoint {waypoint}, {first}/{second}: p-value and A12 recompute",
        )


def validateOutputFiles(
    analysisPath,
    vesselName,
    experimentInfoMap,
    report,
):
    base = Path(analysisPath) / vesselName / "plots"
    expected = [
        base / "HV" / "boxPlotHV.png",
        base / "HV" / "HVReferencePoints.csv",
        base / "HV" / "HVReferencePoints.tex",
        base / "HV" / "StatisticalTestsApproaches.tex",
        base / "HV" / "StatisticalTestsFullWPset.tex",
        base / "Time" / "boxPlotTimeWP.png",
        base / "Time" / "boxPlotTimeAll.png",
        base / "Time" / "boxPlotTimeUsage-accumulated.png",
        base / "Time" / "Heatmap_minTime.png",
        base / "Time" / "timeUsage_results_table.tex",
        base / "Time" / "timeUsage_results_table_accumluated.tex",
        base / "Time" / "timeUsage_per_wpt.tex",
        base / "Distance" / "Heatmap_distance.png",
    ]

    if "RandomSearch" in experimentInfoMap:
        expected.append(base / "HV" / "StatisticalTestsRandom.tex")

    for approach in experimentInfoMap:
        if approach.startswith("FullWP"):
            expected.append(
                base / "HV" / f"StatisticalTests{approach}set.tex"
            )

    missing = [str(filename) for filename in expected if not filename.is_file()]
    report.check(
        not missing,
        "All expected plot and LaTeX files exist"
        if not missing
        else "Missing output files: " + ", ".join(missing),
    )


def finite(values):
    values = np.asarray(values, dtype=float).reshape(-1)
    return values[np.isfinite(values)]


def arraysClose(first, second):
    first = np.asarray(first, dtype=float).reshape(-1)
    second = np.asarray(second, dtype=float).reshape(-1)
    return first.shape == second.shape and np.allclose(
        first,
        second,
        rtol=1e-10,
        atol=1e-12,
        equal_nan=True,
    )


def scalarClose(first, second):
    return bool(
        np.isclose(
            first,
            second,
            rtol=1e-10,
            atol=1e-12,
            equal_nan=True,
        )
    )


def finishReport(report, analysisPath, vesselName):
    text = report.text()
    folder = Path(analysisPath) / vesselName
    folder.mkdir(parents=True, exist_ok=True)
    filename = folder / "validation-report.txt"
    filename.write_text(text, encoding="utf-8")
    print(text, end="")
    print(f"Validation report: {filename}")
    return not report.failed


def main():
    projectRoot = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser()
    parser.add_argument("vesselName")
    parser.add_argument(
        "exportPath",
        nargs="?",
        default=projectRoot / "analysisData",
    )
    parser.add_argument(
        "analysisPath",
        nargs="?",
        default=projectRoot / "analysisPythonResults",
    )
    parser.add_argument("--without-plots", action="store_true")
    arguments = parser.parse_args()

    valid = validateAnalysisResults(
        arguments.vesselName,
        arguments.exportPath,
        arguments.analysisPath,
        requirePlots=not arguments.without_plots,
    )
    raise SystemExit(0 if valid else 1)


if __name__ == "__main__":
    main()
