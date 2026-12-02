from pathlib import Path

from .dataProcessing.TypesOfPaths.calculatePathClassification import (
    calculatePathClassification,
)
from .loadExperimentsStatus import loadExperimentsStatus
from .resultFiles.saveAnalysisResults import saveAnalysisResults


def calculatePathForEachApproach(
    vesselName,
    resultsPath,
    analysisPath,
    reuseSavedResults=True,
):
    filename = Path(analysisPath) / vesselName / "results" / "classification.pkl"

    if reuseSavedResults and filename.is_file():
        return

    experimentInfoMap = loadExperimentsStatus(vesselName)
    experimentInfoMap = {
        approach: numbers
        for approach, numbers in experimentInfoMap.items()
        if numbers and not approach.endswith("_TimeCutoff")
    }

    selectionTypeClassification, distancesIntervall = (
        calculatePathClassification(
            vesselName,
            experimentInfoMap,
            resultsPath,
        )
    )

    values = {
        "selectionTypeClassification": selectionTypeClassification,
        "distancesIntervall": distancesIntervall,
        "experimentInfoMap": experimentInfoMap,
    }

    saveAnalysisResults(analysisPath, vesselName, "classification", values)
