from pathlib import Path

from .dataProcessing.TypesOfPaths.calculatePathClassification import (
    calculatePathClassification,
)
from .loadExperimentsStatus import loadExperimentsStatus
from .resultFiles.loadAnalysisResults import loadAnalysisResults
from .resultFiles.saveAnalysisResults import (
    saveAnalysisResults,
    saveApproachResults,
)


def calculatePathForEachApproach(
    vesselName,
    resultsPath,
    analysisPath,
    reuseSavedResults=True,
):
    filename = Path(analysisPath) / vesselName / "results" / "classification.pkl"

    experimentInfoMap = loadExperimentsStatus(vesselName)
    experimentInfoMap = {
        approach: numbers
        for approach, numbers in experimentInfoMap.items()
        if numbers and not approach.endswith("_TimeCutoff")
    }

    selectionTypeClassification = {}
    distancesIntervall = None

    if reuseSavedResults and filename.is_file():
        saved = loadAnalysisResults(analysisPath, vesselName, "classification")
        if saved.get("complete", True):
            return
        selectionTypeClassification = saved["selectionTypeClassification"]
        distancesIntervall = saved["distancesIntervall"]

    def saveCheckpoint(classification, distances, approach):
        completed = sorted(classification[approach])
        saveApproachResults(
            analysisPath,
            vesselName,
            approach,
            "classification",
            {
                "experiments": classification[approach],
                "experimentNumbers": completed,
                "complete": completed == sorted(experimentInfoMap[approach]),
            },
        )
        saveAnalysisResults(
            analysisPath,
            vesselName,
            "classification",
            {
                "selectionTypeClassification": classification,
                "distancesIntervall": distances,
                "experimentInfoMap": experimentInfoMap,
                "complete": False,
            },
        )

    selectionTypeClassification, distancesIntervall = (
        calculatePathClassification(
            vesselName,
            experimentInfoMap,
            resultsPath,
            analysisPath,
            not reuseSavedResults,
            selectionTypeClassification,
            distancesIntervall,
            saveCheckpoint,
        )
    )

    values = {
        "selectionTypeClassification": selectionTypeClassification,
        "distancesIntervall": distancesIntervall,
        "experimentInfoMap": experimentInfoMap,
        "complete": True,
    }

    saveAnalysisResults(analysisPath, vesselName, "classification", values)
