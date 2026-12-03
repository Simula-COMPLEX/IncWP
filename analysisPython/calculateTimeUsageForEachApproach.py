from pathlib import Path

import numpy as np

from .resultFiles.loadAnalysisResults import loadAnalysisResults
from .resultFiles.loadExperimentResults import loadExperimentResults
from .resultFiles.saveAnalysisResults import (
    saveAnalysisResults,
    saveApproachResults,
)


def calculateTimeUsageForEachApproach(
    vesselName,
    resultsPath,
    analysisPath,
    reuseSavedResults=True,
):
    filename = Path(analysisPath) / vesselName / "results" / "timing.pkl"

    if reuseSavedResults and filename.is_file():
        return

    classification = loadAnalysisResults(
        analysisPath,
        vesselName,
        "classification",
    )
    experimentInfoMap = classification["experimentInfoMap"]
    selectionTypeTimeStamps = {}

    for approach, experimentNumbers in experimentInfoMap.items():
        experiments = {}

        for experimentNumber in experimentNumbers:
            experiment = loadExperimentResults(
                resultsPath,
                vesselName,
                approach,
                experimentNumber,
                analysisPath,
                not reuseSavedResults,
            )

            if approach.startswith("FullWP"):
                lastWaypoint = max(experiment["waypoints"])
                experiments[experimentNumber] = experiment["waypoints"][
                    lastWaypoint
                ]["timestamps"]
            else:
                experiments[experimentNumber] = {
                    waypoint: values["timestamps"]
                    for waypoint, values in experiment["waypoints"].items()
                }

        selectionTypeTimeStamps[approach] = experiments
        saveApproachResults(
            analysisPath,
            vesselName,
            approach,
            "timing",
            {
                "experiments": experiments,
                "experimentNumbers": sorted(experiments),
                "complete": True,
            },
        )

    values = {
        "selectionTypeTimeStamps": selectionTypeTimeStamps,
        "experimentInfoMap": experimentInfoMap,
    }
    saveAnalysisResults(analysisPath, vesselName, "timing", values)

    approachtimeusageMatrix = []

    for approach, experiments in selectionTypeTimeStamps.items():
        experimentTimes = []

        for timestamps in experiments.values():
            if approach.startswith("FullWP"):
                values = np.asarray(timestamps).reshape(-1)
                experimentTimes.append(values[-1] - values[0])
            else:
                total = 0
                for waypointTimestamps in timestamps.values():
                    values = np.asarray(waypointTimestamps)
                    total += values[-1, -1] - values[0, 0]
                experimentTimes.append(total)

        approachtimeusageMatrix.append(
            [approach, float(np.mean(experimentTimes))]
        )

    return approachtimeusageMatrix
