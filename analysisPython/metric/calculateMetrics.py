from pathlib import Path

import numpy as np
from scipy.stats import PermutationMethod, mannwhitneyu
from sklearn.cluster import DBSCAN

from ..resultFiles.loadAnalysisResults import loadAnalysisResults
from ..resultFiles.saveAnalysisResults import saveAnalysisResults


def calculateMetrics(
    vesselName,
    analysisPath,
    reuseSavedResults=True,
    includeDbscan=True,
):
    filename = Path(analysisPath) / vesselName / "results" / "finalResults.pkl"
    if reuseSavedResults and filename.is_file():
        savedResults = loadAnalysisResults(
            analysisPath,
            vesselName,
            "finalResults",
        )
        if not includeDbscan or savedResults.get("dbscanIncluded", False):
            return savedResults

        combined = loadAnalysisResults(
            analysisPath,
            vesselName,
            "combinedResults",
        )
        savedResults["metrics"] = calculateUniqueClusters(
            savedResults["metrics"],
            combined["approachDataMap"],
        )
        savedResults["dbscanIncluded"] = True
        saveAnalysisResults(
            analysisPath,
            vesselName,
            "finalResults",
            savedResults,
        )
        return savedResults

    combined = loadAnalysisResults(
        analysisPath,
        vesselName,
        "combinedResults",
    )
    experimentInfoMap = combined["experimentInfoMap"]
    approachDataMap = combined["approachDataMap"]
    approachSortedInfoMap = combined["approachSortedInfoMap"]
    waypointRangesMap = combined["waypointRangesMap"]

    metrics = calculateClassificationAndTime(
        experimentInfoMap,
        waypointRangesMap,
        approachDataMap,
        approachSortedInfoMap,
    )
    metrics, strangeExperiments = calculateHV(
        metrics,
        experimentInfoMap,
        approachSortedInfoMap,
        waypointRangesMap,
    )
    metrics = calculateStatistaltests(
        metrics,
        experimentInfoMap,
        waypointRangesMap,
    )
    metrics = calculateUniquePoints(metrics, approachDataMap)
    if includeDbscan:
        metrics = calculateUniqueClusters(metrics, approachDataMap)
    metrics = calculateCrowdingDistance(
        metrics,
        experimentInfoMap,
        approachSortedInfoMap,
    )

    values = {
        "metrics": metrics,
        "metricsWithoutFullpath": {},
        "strangeExperiments": strangeExperiments,
        "dbscanIncluded": includeDbscan,
    }
    saveAnalysisResults(analysisPath, vesselName, "finalResults", values)
    return values


def calculateClassificationAndTime(
    experimentInfoMap,
    waypointRangesMap,
    approachDataMap,
    approachSortedInfoMap,
):
    metrics = {}

    for waypoint in waypointRangesMap:
        waypointMetrics = {}

        for approach, experimentNumbers in experimentInfoMap.items():
            data = approachDataMap[approach][waypoint]
            runs = approachSortedInfoMap[approach][waypoint]
            counts = np.zeros(3, dtype=int)
            names = ["missing", "unstable", "stable"]

            for number in experimentNumbers:
                classes = np.asarray(runs[number]["classes"], dtype=str)

                if approach.startswith("FullWP"):
                    missingEarlier = np.zeros(len(classes), dtype=bool)

                    for previousWaypoint in range(2, waypoint):
                        previous = approachSortedInfoMap[approach][
                            previousWaypoint
                        ][number]
                        missingEarlier |= (
                            np.asarray(previous["classes"], dtype=str)
                            == "missing"
                        )

                    classes = classes[~missingEarlier]

                for index, name in enumerate(names):
                    counts[index] += np.sum(classes == name)

            endTimes = np.asarray(data["approachTimeExperiments"])
            timeInfo = {
                "approachTimeExperiments": endTimes,
                "MaxTime": np.max(endTimes),
                "MinTime": np.min(endTimes),
                "AverageTime": np.mean(endTimes),
                "exNums": np.asarray(experimentNumbers),
            }
            if any("fullSearchTime" in run for run in runs.values()):
                timeInfo["fullSearchTimes"] = np.asarray([
                    runs[number].get("fullSearchTime", np.nan)
                    for number in experimentNumbers
                ])
            waypointMetrics[approach] = {
                "classificationCounts": counts,
                "wayPointTimeInfo": timeInfo,
            }

        metrics[waypoint] = waypointMetrics

    return metrics


def calculateHV(
    metrics,
    experimentInfoMap,
    approachSortedInfoMap,
    waypointRangesMap,
):
    strangeExperiments = []

    for waypoint, ranges in waypointRangesMap.items():
        reference = np.asarray([-ranges[2], ranges[4]])

        for approach, numbers in experimentInfoMap.items():
            scores = []
            scoredNumbers = []

            for number in numbers:
                run = approachSortedInfoMap[approach][waypoint][number]
                objectives = np.asarray(run["objectives,"]).copy()
                constraints = np.asarray(run["constraints"])
                if constraints.ndim == 1:
                    constraints = constraints[:, None]

                objectives[:, 1] *= (
                    (waypoint - 1) / (ord(str(waypoint)) - 1)
                )

                eligible = (
                    np.all(np.isfinite(objectives), axis=1)
                    & (np.abs(objectives[:, 0]) <= 1e8)
                )
                objectives = objectives[eligible]
                constraints = constraints[eligible]
                feasible = np.all(constraints <= 0, axis=1)
                objectives = objectives[feasible]

                if len(objectives) == 0:
                    strangeExperiments.append(
                        ["0", approach, str(waypoint), str(number)]
                    )
                    continue

                front = nondominated(objectives)
                shifted = front.copy()
                shifted[:, 0] -= ranges[2]

                if np.all(reference > 0) and np.all(np.isfinite(reference)):
                    normalized = shifted / reference
                    samples = np.random.random((10000, normalized.shape[1]))
                    dominated = np.zeros(10000, dtype=bool)
                    unchecked = np.all(
                        samples > np.min(normalized, axis=0),
                        axis=1,
                    )

                    for point in normalized:
                        if not np.any(unchecked):
                            break

                        selected = np.flatnonzero(unchecked)
                        current = np.all(
                            samples[selected] > point,
                            axis=1,
                        )
                        dominated[selected] = current
                        unchecked[selected[current]] = False

                    scores.append(float(np.mean(dominated)))
                else:
                    scores.append(np.nan)

                scoredNumbers.append(number)

            metrics[waypoint][approach]["HV"] = np.asarray(scores)
            metrics[waypoint][approach]["experimentNumbers"] = np.asarray(
                scoredNumbers
            )
            metrics[waypoint][approach]["HVReferencePoint"] = reference
            metrics[waypoint][approach]["HVObjectiveOffset"] = np.asarray(
                [-ranges[2], 0]
            )
            metrics[waypoint][approach]["HVOriginalReferencePoint"] = np.asarray(
                [0, ranges[4]]
            )

    return metrics, strangeExperiments


def nondominated(objectives):
    keep = np.ones(len(objectives), dtype=bool)

    for index, point in enumerate(objectives):
        if not keep[index]:
            continue

        dominated = np.all(objectives <= point, axis=1) & np.any(
            objectives < point, axis=1
        )
        if np.any(dominated):
            keep[index] = False

    return objectives[keep]

def calculateStatistaltests(metrics, experimentInfoMap, waypointRangesMap):
    approaches = sorted(experimentInfoMap)

    for waypoint in waypointRangesMap:
        comparisons = [
            [
                "appraoch A",
                "appraoch B",
                "Mann-Whitney U test p-value",
                "A12 value",
                "Final vote",
            ]
        ]

        for firstIndex, first in enumerate(approaches):
            for second in approaches[firstIndex + 1 :]:
                firstValues = np.asarray(metrics[waypoint][first]["HV"])
                secondValues = np.asarray(metrics[waypoint][second]["HV"])
                firstValues = firstValues[np.isfinite(firstValues)]
                secondValues = secondValues[np.isfinite(secondValues)]
                pvalue = np.nan
                effect = np.nan

                if len(firstValues) and len(secondValues):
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
                    pvalue = test.pvalue
                    effect = test.statistic / (
                        len(firstValues) * len(secondValues)
                    )

                if pvalue < 0.05 and effect > 0.5:
                    vote = first
                elif pvalue < 0.05 and effect < 0.5:
                    vote = second
                elif pvalue >= 0.05 or effect == 0.5:
                    vote = "ND"
                else:
                    vote = ""

                comparisons.append(
                    [first, second, str(pvalue), str(effect), vote]
                )

        metrics[waypoint]["StatisticalComparisonResults"] = np.asarray(
            comparisons,
            dtype=str,
        )

    return metrics

def calculateUniquePoints(metrics, approachDataMap):
    for waypoint in metrics:
        approaches = [
            approach
            for approach in approachDataMap
            if waypoint in approachDataMap[approach]
        ]

        for approach in approaches:
            data = approachDataMap[approach][waypoint]
            decisions = np.round(np.asarray(data["decisions"]), 1)
            classes = np.asarray(data["classes"], dtype=str)
            categories = [
                decisions,
                decisions[classes == "stable"],
                decisions[classes == "unstable"],
                decisions[classes == "missing"],
            ]
            uniquePercentages = [
                uniquePercentage(values) for values in categories
            ]
            otherData = [
                approachDataMap[other][waypoint]
                for other in approaches
                if other != approach
            ]
            otherCategories = []

            for category in (None, "stable", "unstable", "missing"):
                arrays = []
                for values in otherData:
                    otherDecisions = np.round(
                        np.asarray(values["decisions"]), 1
                    )
                    otherClasses = np.asarray(values["classes"], dtype=str)
                    if category is not None:
                        otherDecisions = otherDecisions[
                            otherClasses == category
                        ]
                    arrays.append(otherDecisions)
                otherCategories.append(
                    np.concatenate(arrays) if arrays else np.empty((0, decisions.shape[1]))
                )

            overlapPercentages = [
                overlapPercentage(values, others)
                for values, others in zip(categories, otherCategories)
            ]
            metrics[waypoint][approach]["uniqueStats"] = np.asarray(
                [
                    ["uniquePoints", *uniquePercentages],
                    ["notInOthers", *overlapPercentages],
                ],
                dtype=str,
            )

    return metrics


def uniquePercentage(values):
    if len(values) == 0:
        return np.nan
    return len(np.unique(values, axis=0)) / len(values) * 100


def overlapPercentage(values, others):
    if len(others) == 0:
        return np.nan
    otherRows = {tuple(row) for row in others}
    return sum(tuple(row) in otherRows for row in values) / len(others) * 100


def calculateUniqueClusters(metrics, approachDataMap):
    for waypoint in metrics:
        approaches = [
            approach
            for approach in approachDataMap
            if waypoint in approachDataMap[approach]
        ]
        clusterData = {}

        for approach in approaches:
            data = approachDataMap[approach][waypoint]
            decisions = np.round(np.asarray(data["decisions"]), 1)
            classes = np.asarray(data["classes"], dtype=str)
            clusterData[approach] = {
                "overallStats": calculateClusterData(decisions),
                "stableStats": calculateClusterData(
                    decisions[classes == "stable"]
                ),
                "unstableStats": calculateClusterData(
                    decisions[classes == "unstable"]
                ),
                "missingStats": calculateClusterData(
                    decisions[classes == "missing"]
                ),
            }

        for approach in approaches:
            values = clusterData[approach]
            result = {"approachClusterData": values}

            for category, outputName in (
                ("overallStats", "countOfuniqueClusterOverall"),
                ("stableStats", "countOfuniqueClusterStable"),
                ("unstableStats", "countOfuniqueClusterUnstable"),
                ("missingStats", "countOfuniqueClusterMissing"),
            ):
                otherCenters = [
                    clusterData[other][category]["clusterCenters"]
                    for other in approaches
                    if other != approach
                ]
                otherCenters = (
                    np.concatenate(otherCenters)
                    if otherCenters
                    else np.empty((0, values[category]["clusterCenters"].shape[1]))
                )
                result[outputName] = countOfuniqueCluster(
                    values[category]["clusterCenters"],
                    otherCenters,
                    5,
                )

            metrics[waypoint][approach]["clusterData"] = result

    return metrics


def calculateClusterData(decisions):
    if len(decisions) == 0:
        return {
            "idx": np.empty(0, dtype=int),
            "correpts": np.empty_like(decisions),
            "nClustersOverall": 0,
            "clusterCenters": np.empty((0, decisions.shape[1])),
            "clusterSizes": np.empty(0, dtype=int),
        }

    model = DBSCAN(eps=5, min_samples=10).fit(decisions)
    labels = model.labels_
    clusters = sorted(label for label in np.unique(labels) if label >= 0)
    centers = np.asarray(
        [np.mean(decisions[labels == label], axis=0) for label in clusters]
    )
    if len(clusters) == 0:
        centers = np.empty((0, decisions.shape[1]))
    sizes = np.asarray(
        [np.sum(labels == label) for label in clusters],
        dtype=int,
    )
    return {
        "idx": labels,
        "correpts": decisions[model.core_sample_indices_],
        "nClustersOverall": len(clusters),
        "clusterCenters": centers,
        "clusterSizes": sizes,
    }


def countOfuniqueCluster(centers, otherCenters, epsilon):
    count = 0
    for center in centers:
        if len(otherCenters) == 0:
            count += 1
        elif not np.any(np.linalg.norm(otherCenters - center, axis=1) < epsilon):
            count += 1
    return count


def calculateCrowdingDistance(metrics, experimentInfoMap, approachSortedInfoMap):
    for waypoint in metrics:
        for approach, experimentNumbers in experimentInfoMap.items():
            meanDistances = np.full(len(experimentNumbers), np.nan)

            for index, number in enumerate(experimentNumbers):
                objectives = np.asarray(
                    approachSortedInfoMap[approach][waypoint][number]["objectives,"]
                )
                eligible = (
                    np.all(np.isfinite(objectives), axis=1)
                    & (np.abs(objectives[:, 0]) <= 1e8)
                )
                distances = crowdingDistance(objectives[eligible])
                distances = distances[np.isfinite(distances)]
                if len(distances):
                    meanDistances[index] = np.mean(distances)

            metrics[waypoint][approach]["crowdingDistance"] = meanDistances
            metrics[waypoint][approach]["crowdingExperimentNumbers"] = np.asarray(
                experimentNumbers
            )

    return metrics


def crowdingDistance(objectives):
    numberOfPoints, numberOfObjectives = objectives.shape
    distances = np.zeros(numberOfPoints)

    if numberOfPoints == 0:
        return distances

    for objective in range(numberOfObjectives):
        order = np.argsort(objectives[:, objective])
        distances[order[0]] = np.inf
        distances[order[-1]] = np.inf
        minimum = objectives[order[0], objective]
        maximum = objectives[order[-1], objective]

        for index in range(1, numberOfPoints - 1):
            distances[order[index]] += (
                objectives[order[index + 1], objective]
                - objectives[order[index - 1], objective]
            ) / (maximum - minimum)

    return distances
