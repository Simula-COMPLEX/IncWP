import logging

import numpy as np

from .calculateNumberOfPeaks import calculateNumberOfPeaks
from ...resultFiles.loadExperimentResults import loadExperimentResults


def calculatePathClassification(
    vesselName,
    experimentInfoMap,
    resultsPath,
    analysisPath,
    overwrite=False,
    selectionTypeClassification=None,
    distancesIntervall=None,
    saveCheckpoint=None,
):
    if selectionTypeClassification is None:
        selectionTypeClassification = {}

    for selectionType, experimentNumbers in experimentInfoMap.items():
        if selectionType.endswith("_TimeCutoff"):
            continue

        experimentsClassification = selectionTypeClassification.setdefault(
            selectionType,
            {},
        )

        for experimentNumber in experimentNumbers:
            if experimentNumber in experimentsClassification:
                continue

            experiment = loadExperimentResults(
                resultsPath,
                vesselName,
                selectionType,
                experimentNumber,
                analysisPath,
                overwrite,
            )

            classification, experimentRanges = calculatePerformancePerSubpath(
                experiment
            )
            experimentsClassification[experimentNumber] = classification

            if distancesIntervall is None:
                distancesIntervall = experimentRanges.copy()
            else:
                distancesIntervall[:, 0] = np.minimum(
                    distancesIntervall[:, 0], experimentRanges[:, 0]
                )
                distancesIntervall[:, 1] = np.maximum(
                    distancesIntervall[:, 1], experimentRanges[:, 1]
                )

            logging.info(
                "Approach paths: %s experiment %d complete",
                selectionType,
                experimentNumber,
            )
            if saveCheckpoint is not None:
                saveCheckpoint(
                    selectionTypeClassification,
                    distancesIntervall,
                    selectionType,
                )

    return selectionTypeClassification, distancesIntervall


def calculatePerformancePerSubpath(experiment):
    numberOfPeaks = {}
    classes = {}
    distances = {}
    ranges = []

    for waypointNumber in sorted(experiment["waypoints"]):
        waypoint = experiment["waypoints"][waypointNumber]

        if "classes" in waypoint:
            waypointPeaks = waypoint["numberOfPeaks"]
            waypointClasses = np.asarray(waypoint["classes"], dtype=str)
            waypointDistances = np.asarray(waypoint["distances"]).reshape(-1)
        else:
            waypointPeaks, waypointClasses = classifyAngles(waypoint)
            waypointDistances = np.linalg.norm(
                waypoint["decisions"] - waypoint["referenceWaypoint"],
                axis=1,
            )

        numberOfPeaks[waypointNumber] = waypointPeaks
        classes[waypointNumber] = waypointClasses
        distances[waypointNumber] = waypointDistances
        ranges.append([waypointDistances.min(), waypointDistances.max()])

    classification = {
        "numberOfPeaks": numberOfPeaks,
        "classes": classes,
        "distances": distances,
    }

    return classification, np.asarray(ranges)


def classifyAngles(waypoint):
    offsets = waypoint["angleOffsets"].astype(int).reshape(-1)
    angles = waypoint["angles"]
    reached = waypoint["reachedWaypoint"].astype(bool).reshape(-1)
    pointDimension = angles.shape[1]

    numberOfPeaks = np.zeros((len(reached), pointDimension), dtype=int)
    classes = np.empty(len(reached), dtype="U8")

    for individual in range(len(reached)):
        if not reached[individual]:
            numberOfPeaks[individual, :] = -1
            classes[individual] = "missing"
            continue

        start = offsets[individual]
        stop = offsets[individual + 1]

        for dimension in range(pointDimension):
            numberOfPeaks[individual, dimension], _ = calculateNumberOfPeaks(
                angles[start:stop, dimension]
            )

        if np.all(numberOfPeaks[individual, :] == 0):
            classes[individual] = "stable"
        else:
            classes[individual] = "unstable"

    return numberOfPeaks, classes
