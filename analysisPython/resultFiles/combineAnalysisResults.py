from .buildAnalysisAggregates import buildAnalysisAggregates
from .loadAnalysisResults import loadAnalysisResults
from .saveAnalysisResults import saveAnalysisResults


def combineAnalysisResults(vesselName, analysisPath, includeTimeLimited=True):
    candidates = loadAnalysisResults(analysisPath, vesselName, "candidates")
    experimentInfoMap = dict(candidates["experimentInfoMap"])
    approachSortedInfoMap = dict(candidates["approachSortedInfoMap"])

    if includeTimeLimited:
        try:
            limited = loadAnalysisResults(
                analysisPath,
                vesselName,
                "timeLimited",
            )
        except FileNotFoundError:
            limited = None

        if limited:
            experimentInfoMap.update(limited["experimentInfoMap"])
            approachSortedInfoMap.update(limited["approachSortedInfoMap"])

    approachDataMap, waypointRangesMap, combinedsolutionsMap = (
        buildAnalysisAggregates(approachSortedInfoMap, experimentInfoMap)
    )

    combined = {
        "approachDataMap": approachDataMap,
        "experimentInfoMap": experimentInfoMap,
        "waypointRangesMap": waypointRangesMap,
        "combinedsolutionsMap": combinedsolutionsMap,
        "approachSortedInfoMap": approachSortedInfoMap,
    }
    saveAnalysisResults(analysisPath, vesselName, "combinedResults", combined)
    return combined
