from pathlib import Path

import numpy as np

from .loadExperimentsStatus import loadExperimentsStatus
from .resultFiles.loadAnalysisResults import loadAnalysisResults
from .resultFiles.loadExperimentResults import loadExperimentResults
from .resultFiles.saveAnalysisResults import (
    saveAnalysisResults,
    saveApproachResults,
)


def extractRawMetrics(
    vesselName,
    resultsPath,
    analysisPath,
    reuseSavedResults=True,
):
    filename = Path(analysisPath) / vesselName / "results" / "candidates.pkl"

    if reuseSavedResults and filename.is_file():
        return

    classification = loadAnalysisResults(
        analysisPath,
        vesselName,
        "classification",
    )
    selectionTypeClassification = classification["selectionTypeClassification"]
    selectedExperiments = loadExperimentsStatus(vesselName)

    experimentInfoMap = {
        approach: sorted(selectionTypeClassification[approach])
        for approach in selectedExperiments
        if selectedExperiments[approach]
        and approach in selectionTypeClassification
        and selectionTypeClassification[approach]
    }
    approachSortedInfoMap = {}

    for approach, experimentNumbers in experimentInfoMap.items():
        waypoints = {}

        for experimentNumber in experimentNumbers:
            experiment = loadExperimentResults(
                resultsPath,
                vesselName,
                approach,
                experimentNumber,
                analysisPath,
                not reuseSavedResults,
            )
            classified = selectionTypeClassification[approach][experimentNumber]

            for waypointNumber, waypoint in experiment["waypoints"].items():
                waypointExperiments = waypoints.setdefault(waypointNumber, {})
                classes = np.asarray(
                    classified["classes"][waypointNumber]
                ).reshape(-1)
                timestamps = np.asarray(waypoint["timestamps"]).reshape(
                    -1,
                    order="F",
                )
                decisions = waypoint["decisions"]

                if not (
                    len(decisions) == len(timestamps) == len(classes)
                ):
                    raise ValueError(
                        "Population, classes and timestamps differ for "
                        f"{approach} experiment {experimentNumber} "
                        f"waypoint {waypointNumber}."
                    )

                waypointExperiments[experimentNumber] = {
                    "classes": classes,
                    "decisions": decisions,
                    "objectives,": waypoint["objectives"],
                    "constraints": waypoint["constraints"],
                    "timestamp": timestamps,
                }
                if "endTime" in waypoint:
                    waypointExperiments[experimentNumber]["endTime"] = waypoint["endTime"]
                    if (
                        waypointNumber == max(experiment["waypoints"])
                        and "fullSearchTime" in experiment
                    ):
                        waypointExperiments[experimentNumber]["fullSearchTime"] = experiment[
                            "fullSearchTime"
                        ]

        approachSortedInfoMap[approach] = waypoints
        saveApproachResults(
            analysisPath,
            vesselName,
            approach,
            "candidates",
            {
                "waypoints": waypoints,
                "experimentNumbers": list(experimentNumbers),
                "complete": True,
            },
        )

    values = {
        "approachSortedInfoMap": approachSortedInfoMap,
        "experimentInfoMap": experimentInfoMap,
    }
    saveAnalysisResults(analysisPath, vesselName, "candidates", values)
