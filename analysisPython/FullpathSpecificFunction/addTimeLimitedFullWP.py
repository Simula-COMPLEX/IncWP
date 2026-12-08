import numpy as np
from pathlib import Path

from ..loadExperimentsStatus import loadExperimentsStatus
from ..resultFiles.loadAnalysisResults import loadAnalysisResults
from ..resultFiles.loadExperimentResults import loadExperimentResults
from ..resultFiles.saveAnalysisResults import saveAnalysisResults


def addTimeLimitedFullWP(
    vesselName,
    resultsPath,
    analysisPath,
    policy="averageIncremental",
    reuseSavedResults=True,
):
    if policy not in {
        "perApproach",
        "slowestIncremental",
        "averageIncremental",
    }:
        raise ValueError(f"Unknown time-limit policy: {policy}")

    savedFile = Path(analysisPath) / vesselName / "results" / "timeLimited.pkl"
    if reuseSavedResults and savedFile.is_file():
        saved = loadAnalysisResults(
            analysisPath,
            vesselName,
            "timeLimited",
        )
        if saved.get("timeLimitPolicy") == policy:
            return saved["timeLimitReport"]

    combined = loadAnalysisResults(analysisPath, vesselName, "candidates")
    classified = loadAnalysisResults(analysisPath, vesselName, "classification")
    timing = loadAnalysisResults(analysisPath, vesselName, "timing")

    experimentInfoMap = combined["experimentInfoMap"]
    approachSortedInfoMap = combined["approachSortedInfoMap"]
    fullNames = [
        name
        for name in experimentInfoMap
        if name.startswith("FullWP") and "_TimeCutoff" not in name
    ]
    incrementalNames = [
        name
        for name in experimentInfoMap
        if name.lower().startswith("incwp")
    ]

    limited = {
        "experimentInfoMap": {},
        "approachSortedInfoMap": {},
        "selectionTypeClassification": {},
        "selectionTypeTimeStamps": {},
        "timeLimitReport": [],
        "timeLimitPolicy": policy,
    }

    if not fullNames or not incrementalNames:
        saveAnalysisResults(analysisPath, vesselName, "timeLimited", limited)
        return limited["timeLimitReport"]

    selectedExperiments = loadExperimentsStatus(vesselName)

    for fullName in fullNames:
        cutoffName = f"{fullName}_TimeCutoff"
        if cutoffName not in selectedExperiments:
            continue

        selectedNumbers = sorted(
            set(experimentInfoMap[fullName])
            & set(selectedExperiments[cutoffName])
        )
        donors = incrementalNames if policy == "perApproach" else [policy]

        for donor in donors:
            if policy == "perApproach":
                donorNumbers = experimentInfoMap[donor]
            else:
                donorNumbers = sorted(
                    set().union(
                        *(set(experimentInfoMap[name]) for name in incrementalNames)
                    )
                )

            numbers = sorted(set(selectedNumbers) & set(donorNumbers))
            if not numbers:
                continue

            name = cutoffName
            if policy == "perApproach":
                name = f"{cutoffName}_{donor}"

            newWaypoints = {
                waypoint: {}
                for waypoint in approachSortedInfoMap[fullName]
            }
            newClasses = {}
            newTimes = {}

            for number in numbers:
                if policy == "perApproach":
                    sources = [donor]
                else:
                    sources = [
                        source
                        for source in incrementalNames
                        if number in experimentInfoMap[source]
                    ]

                budgets = [
                    incrementalRuntime(
                        resultsPath,
                        vesselName,
                        source,
                        number,
                        timing["selectionTypeTimeStamps"],
                        analysisPath,
                        not reuseSavedResults,
                    )
                    for source in sources
                ]

                if policy == "averageIncremental":
                    budget = float(np.mean(budgets))
                    timeSource = f"mean({', '.join(sources)})"
                else:
                    index = int(np.argmax(budgets))
                    budget = float(budgets[index])
                    timeSource = sources[index]

                times = np.asarray(
                    timing["selectionTypeTimeStamps"][fullName][number]
                ).reshape(-1)
                keep = times <= budget
                originalClassification = classified[
                    "selectionTypeClassification"
                ][fullName][number]

                peaks = {}
                classes = {}
                distances = {}

                for waypoint in newWaypoints:
                    original = approachSortedInfoMap[fullName][waypoint][number]
                    copied = {
                        field: np.asarray(values)[keep]
                        for field, values in original.items()
                    }
                    copied["endTime"] = min(budget, float(times[-1]))
                    copied["timeBudget"] = budget
                    newWaypoints[waypoint][number] = copied

                    peaks[waypoint] = np.asarray(
                        originalClassification["numberOfPeaks"][waypoint]
                    )[keep]
                    classes[waypoint] = np.asarray(
                        originalClassification["classes"][waypoint]
                    )[keep]
                    distances[waypoint] = np.asarray(
                        originalClassification["distances"][waypoint]
                    )[keep]

                newClasses[number] = {
                    "numberOfPeaks": peaks,
                    "classes": classes,
                    "distances": distances,
                }
                newTimes[number] = times[keep]
                limited["timeLimitReport"].append(
                    {
                        "Approach": name,
                        "TimeSource": timeSource,
                        "Experiment": number,
                        "CutoffSeconds": budget,
                        "RetainedIndividuals": int(np.sum(keep)),
                    }
                )

            limited["experimentInfoMap"][name] = numbers
            limited["approachSortedInfoMap"][name] = newWaypoints
            limited["selectionTypeClassification"][name] = newClasses
            limited["selectionTypeTimeStamps"][name] = newTimes

    saveAnalysisResults(analysisPath, vesselName, "timeLimited", limited)
    return limited["timeLimitReport"]


def incrementalRuntime(
    resultsPath,
    vesselName,
    approach,
    number,
    timestamps,
    analysisPath,
    overwrite,
):
    experiment = loadExperimentResults(
        resultsPath,
        vesselName,
        approach,
        number,
        analysisPath,
        overwrite,
    )

    fullTime = experiment.get("fullSearchTime", np.nan)
    if np.isfinite(fullTime) and fullTime >= 0:
        return fullTime

    seconds = 0.0
    for waypoint, values in timestamps[approach][number].items():
        elapsed = experiment["waypoints"][waypoint].get("endTime")
        if elapsed is None:
            elapsed = float(np.asarray(values).reshape(-1)[-1])
        seconds += elapsed

    return seconds
