import pickle
import re
from functools import cache
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from ..dataProcessing.TypesOfPaths.calculateNumberOfPeaks import (
    calculateNumberOfPeaks,
)


@cache
def loadExperimentResults(
    resultsPath,
    vesselName,
    approach,
    experimentNumber,
    analysisPath=None,
    overwrite=False,
):
    savedFile = None
    if analysisPath is not None:
        savedFile = (
            Path(analysisPath)
            / vesselName
            / "preprocessed"
            / approach
            / f"experiment-{experimentNumber}.pkl"
        )
        if savedFile.is_file() and not overwrite:
            with savedFile.open("rb") as source:
                return pickle.load(source)

    folder = (
        Path(resultsPath)
        / vesselName
        / f"{approach}-exNum{experimentNumber}"
    )
    if approach.startswith("FullWP"):
        referenceWaypoints = fullReferenceWaypoints(folder)
    else:
        referenceWaypoints = incrementalReferenceWaypoints(folder)

    experiment = {
        "vesselName": vesselName,
        "approach": approach,
        "experimentNumber": experimentNumber,
        "pointDimension": referenceWaypoints.shape[1],
        "numWaypoints": len(referenceWaypoints),
        "waypoints": {},
    }

    finalInformation = folder / "finalInformation.mat"
    if finalInformation.is_file():
        saved = readMat(finalInformation, "fullSearchTime")
        if "fullSearchTime" in saved:
            experiment["fullSearchTime"] = float(saved["fullSearchTime"])

    if approach.startswith("FullWP"):
        experiment["waypoints"] = loadFullWP(folder, referenceWaypoints)
    else:
        experiment["waypoints"] = loadIncremental(
            folder,
            referenceWaypoints,
            approach,
        )

    if savedFile is not None:
        savedFile.parent.mkdir(parents=True, exist_ok=True)
        temporary = savedFile.with_suffix(".pkl.tmp")
        with temporary.open("wb") as destination:
            pickle.dump(
                experiment,
                destination,
                protocol=pickle.HIGHEST_PROTOCOL,
            )
        temporary.replace(savedFile)

    return experiment


def fullReferenceWaypoints(folder):
    decisions = matrix(
        readMat(folder / "ObjectivesUnsplit.mat", "decsMatrix")["decsMatrix"]
    )
    pattern = re.compile(r"^WptIdx-resultsWpt-(\d+)-population\.mat$")
    waypoints = {
        int(match.group(1))
        for path in folder.iterdir()
        if (match := pattern.match(path.name))
    }
    numberOfWaypoints = len(waypoints)
    pointDimension = decisions.shape[1] // numberOfWaypoints
    return decisions[0].reshape(numberOfWaypoints, pointDimension)


def incrementalReferenceWaypoints(folder):
    pattern = re.compile(r"^WptIdx-(\d+)-iter1\.mat$")
    waypointNumbers = sorted(
        int(match.group(1))
        for path in folder.iterdir()
        if (match := pattern.match(path.name))
    )
    reference = []

    for waypoint in waypointNumbers:
        points = matrix(
            readMat(
                folder / f"WptIdx-{waypoint}-iter1.mat",
                "wayPoints",
            )["wayPoints"]
        )
        reference.append(points[-1])

    return np.asarray(reference, dtype=float)


def loadFullWP(folder, referenceWaypoints):
    source = readMat(
        folder / "ObjectivesUnsplit.mat",
        "decsMatrix",
        "consMatrix",
    )
    decisions = np.asarray(source["decsMatrix"], dtype=float)
    constraints = column(source["consMatrix"])
    pointDimension = referenceWaypoints.shape[1]
    waypoints = {}

    for waypoint in range(2, len(referenceWaypoints) + 2):
        population = readMat(
            folder / f"WptIdx-resultsWpt-{waypoint}-population.mat",
            "prevObjectives",
            "distancesWpt",
            "missingPathsFlag",
        )
        result = readMat(
            folder / f"WptIdx-resultsWpt-{waypoint}.mat",
            "timestamps",
            "numPeaksMatrixWpt",
        )

        start = (waypoint - 2) * pointDimension
        stop = start + pointDimension
        peaks = np.asarray(result["numPeaksMatrixWpt"], dtype=int).transpose()
        missing = np.asarray(
            population["missingPathsFlag"], dtype=bool
        ).reshape(-1)
        classes = np.full(len(missing), "unstable", dtype="U8")
        classes[np.all(peaks == 0, axis=1)] = "stable"
        classes[missing] = "missing"

        waypoints[waypoint] = {
            "decisions": decisions[:, start:stop],
            "objectives": matrix(population["prevObjectives"]),
            "constraints": constraints,
            "timestamps": column(result["timestamps"]),
            "classes": classes,
            "numberOfPeaks": peaks,
            "distances": column(population["distancesWpt"]),
            "referenceWaypoint": referenceWaypoints[waypoint - 2],
        }

    return waypoints


def loadIncremental(folder, referenceWaypoints, approach):
    waypoints = {}
    kmeans = re.match(r"^IncWP_K\d+Means$", approach) is not None
    previousHistories = None

    for waypoint in range(2, len(referenceWaypoints) + 2):
        populationFiles = generationFiles(folder, waypoint)
        rawObjectives = []
        missingFlags = []

        for populationFile in populationFiles:
            saved = readMat(populationFile, "objectivesWithoutPrevList")
            rawObjectives.append(matrix(saved["objectivesWithoutPrevList"]))

            pathFile = Path(
                str(populationFile).replace("-population-", "-paths-")
            )
            path = readMat(pathFile, "missingPathLabel")
            missingFlags.append(
                np.asarray(path["missingPathLabel"], dtype=bool).reshape(-1)
            )

        rawObjectives = np.concatenate(rawObjectives, axis=0)
        missing = np.concatenate(missingFlags)
        resultFile = folder / f"WptIdx-resultsWpt-{waypoint}.mat"
        branchStarts = None
        if kmeans:
            prepared = readMat(resultFile, "mappingOfIndexes", "timestamp")
            mapping = matrix(prepared["mappingOfIndexes"])
            newParents = np.flatnonzero(np.diff(mapping[:, 2])) + 1
            branchStarts = set(mapping[newParents, 1].astype(int))
            histories = kmeansHistories(
                rawObjectives,
                mapping,
                previousHistories,
            )
            objectives = historyObjectives(histories, rawObjectives)
            previousHistories = histories
        else:
            prepared = readMat(resultFile, "prevWptObjectiveScores")
            previous = matrix(prepared["prevWptObjectiveScores"])
            objectives = incrementalObjectives(
                rawObjectives,
                previous,
                waypoint,
            )
        decisions, peaks, classes = readCandidates(
            folder,
            waypoint,
            len(rawObjectives),
            referenceWaypoints.shape[1],
        )

        waypoints[waypoint] = {
            "decisions": decisions,
            "objectives": objectives,
            "constraints": missing.astype(float).reshape(-1, 1),
            "timestamps": waypointTimestamps(populationFiles, branchStarts),
            "classes": classes,
            "numberOfPeaks": peaks,
            "distances": np.linalg.norm(
                decisions - referenceWaypoints[waypoint - 2],
                axis=1,
            ),
            "referenceWaypoint": referenceWaypoints[waypoint - 2],
        }
        if kmeans:
            times = waypoints[waypoint]["timestamps"]
            waypoints[waypoint]["endTime"] = float(prepared.get("timestamp", times[-1, 0]))

    return waypoints


def kmeansHistories(current, mapping, previous):
    if previous is None:
        return current[:, None, :]

    parents = mapping[:, 2].astype(int) - 1
    return np.concatenate(
        [previous[parents], current[:, None, :]],
        axis=1,
    )


def historyObjectives(histories, current):
    objectives = np.column_stack(
        [
            np.mean(histories[:, :, 0], axis=1),
            np.mean(histories[:, :, 1], axis=1),
        ]
    )
    missing = np.abs(current[:, 0]) >= 999999999
    objectives[missing, 0] = -999999999
    return objectives


def readCandidates(folder, waypoint, count, pointDimension):
    decisions = np.zeros((count, pointDimension))
    peaks = np.zeros((count, pointDimension), dtype=int)
    classes = np.empty(count, dtype="U8")

    for index in range(count):
        saved = readMat(
            folder / f"WptIdx-{waypoint}-iter{index + 1}.mat",
            "wayPoints",
            "angles",
            "reachedWaypoint",
        )
        points = matrix(saved["wayPoints"])
        decisions[index] = points[-1]

        if not bool(saved["reachedWaypoint"]):
            peaks[index] = -1
            classes[index] = "missing"
            continue

        angles = matrix(saved["angles"])
        for dimension in range(pointDimension):
            peaks[index, dimension], _ = calculateNumberOfPeaks(
                angles[:, dimension]
            )

        if np.all(peaks[index] == 0):
            classes[index] = "stable"
        else:
            classes[index] = "unstable"

    return decisions, peaks, classes


def incrementalObjectives(current, previous, waypoint):
    if previous.size == 0:
        objectives = current.copy()
    else:
        objectives = np.column_stack(
            [
                (current[:, 0] + np.sum(previous[:, 0]))
                / (len(previous) + 1),
                current[:, 1] + np.sum(previous[:, 1]),
            ]
        )

    missing = np.abs(current[:, 0]) >= 999999999
    objectives[missing, 0] = -999999999
    objectives[:, 1] /= waypoint - 1
    return objectives


def waypointTimestamps(populationFiles, branchStarts=None):
    timestamps = []
    offset = 0.0
    previousRawEnd = 0.0
    previousLength = 0

    for index, populationFile in enumerate(populationFiles):
        population = readMat(populationFile, "objectivesWithoutPrevList")
        count = len(matrix(population["objectivesWithoutPrevList"]))
        pathFile = Path(
            str(populationFile).replace("-population-", "-paths-")
        )
        raw = np.asarray(
            readMat(pathFile, "timestamps")["timestamps"], dtype=float
        ).reshape(-1, order="F")
        current = raw[-count:]

        if branchStarts is None:
            newSearch = index > 0 and (
                len(raw) < previousLength or current[0] < previousRawEnd
            )
        else:
            generation = int(populationFile.stem.rsplit("-g", 1)[-1])
            newSearch = generation in branchStarts
        if newSearch:
            offset = timestamps[-1]

        timestamps.extend(offset + current)
        previousRawEnd = current[-1]
        previousLength = len(raw)

    return np.asarray(timestamps).reshape(-1, 1)


def generationFiles(folder, waypoint):
    pattern = re.compile(
        rf"^WptIdx-{waypoint}-population-g(\d+)\.mat$"
    )
    files = []

    for path in folder.iterdir():
        match = pattern.match(path.name)
        if match:
            files.append((int(match.group(1)), path))

    return [path for _, path in sorted(files)]


def readMat(filename, *names):
    return loadmat(
        filename,
        variable_names=names,
        squeeze_me=True,
        struct_as_record=False,
    )


def matrix(values):
    values = np.asarray(values)
    if values.size == 0:
        return np.empty((0, 2))
    if values.ndim == 1:
        return values.reshape(1, -1)
    return values


def column(values):
    return np.asarray(values).reshape(-1, 1)
