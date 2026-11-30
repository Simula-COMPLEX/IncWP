from pathlib import Path

import h5py
import numpy as np

from ..dataProcessing.TypesOfPaths.calculateNumberOfPeaks import calculateNumberOfPeaks
from ..loadExperimentsStatus import loadExperimentsStatus
from ..resultFiles.loadExportedExperiment import loadFullpathGenerations, writeProcessedFullpath


def FullpathResultsIntoIncremental(vesselName, exportPath, reuseSavedResults=True):
    experimentInfoMap = loadExperimentsStatus(vesselName)

    for approach, experimentNumbers in experimentInfoMap.items():
        if not approach.startswith("FullWP") or "_TimeCutoff" in approach:
            continue

        for experimentNumber in experimentNumbers:
            singleFullpathResultsIntoIncremental(
                vesselName,
                exportPath,
                approach,
                experimentNumber,
                reuseSavedResults,
            )


def singleFullpathResultsIntoIncremental(
    vesselName,
    exportPath,
    approach,
    experimentNumber,
    reuseSavedResults=True,
):
    filename = (
        Path(exportPath)
        / vesselName
        / approach
        / f"experiment-{experimentNumber}.h5"
    )

    if reuseSavedResults and filename.is_file():
        with h5py.File(filename, "r") as saved:
            if "waypoints" in saved:
                return

    filename, generations, reference = loadFullpathGenerations(
        exportPath,
        vesselName,
        approach,
        experimentNumber,
    )
    decisions = np.concatenate([generation["decisions"] for generation in generations])
    constraints = np.concatenate([generation["constraints"] for generation in generations])
    subPathDistances = np.concatenate(
        [generation["subPathDistances"] for generation in generations],
        axis=1,
    )
    pointDimension = decisions.shape[1] // subPathDistances.shape[0]
    numberOfWaypoints = subPathDistances.shape[0]
    waypointDecisions = decisions.reshape(
        len(decisions),
        numberOfWaypoints,
        pointDimension,
    )
    deviations = np.linalg.norm(
        waypointDecisions - reference[None, :, :],
        axis=2,
    )
    classifications, peakCounts = classifyGenerations(
        generations,
        numberOfWaypoints,
        pointDimension,
    )
    timestamps = np.asarray(generations[-1]["timestamps"]).reshape(-1)
    waypoints = {}

    for waypointIndex in range(numberOfWaypoints):
        currentDistances = subPathDistances[: waypointIndex + 1]
        missing = (
            np.abs(subPathDistances[waypointIndex]) > 1e8
        ) | (classifications[:, waypointIndex] == "missing")
        objectives = np.zeros(len(decisions))

        if waypointIndex == 0:
            objectives[~missing] = currentDistances[0, ~missing]
        else:
            objectives[~missing] = np.mean(currentDistances[:, ~missing], axis=0)

        objectives[missing] = -999999999
        objectives = -objectives
        proximity = np.mean(deviations[:, : waypointIndex + 1], axis=1)
        waypoints[waypointIndex + 2] = {
            "decisions": waypointDecisions[:, waypointIndex, :],
            "objectives": np.column_stack([objectives, proximity]),
            "constraints": constraints,
            "timestamps": timestamps,
            "classes": classifications[:, waypointIndex],
            "numberOfPeaks": peakCounts[:, waypointIndex, :],
            "distances": proximity,
            "referenceWaypoint": reference[waypointIndex],
        }

    writeProcessedFullpath(filename, waypoints)


def classifyGenerations(generations, numberOfWaypoints, pointDimension):
    numberOfIndividuals = sum(
        len(generation["angleOffsets"]) - 1 for generation in generations
    )
    classes = np.full((numberOfIndividuals, numberOfWaypoints), "missing", dtype="U8")
    peaks = np.full(
        (numberOfIndividuals, numberOfWaypoints, pointDimension),
        -1,
        dtype=int,
    )
    outputIndex = 0

    for generation in generations:
        angles = generation["angles"]
        angleOffsets = generation["angleOffsets"].astype(int).reshape(-1)
        transitionIndices = generation["transitionIndices"].astype(int).reshape(-1)
        transitionOffsets = generation["transitionOffsets"].astype(int).reshape(-1)

        for individual in range(len(angleOffsets) - 1):
            angleStart = angleOffsets[individual]
            angleStop = angleOffsets[individual + 1]
            candidateAngles = angles[angleStart:angleStop]
            transitionStart = transitionOffsets[individual]
            transitionStop = transitionOffsets[individual + 1]
            transitions = transitionIndices[transitionStart:transitionStop]
            boundaries = np.concatenate([[1], transitions]).astype(int) - 1

            for waypointIndex in range(len(transitions)):
                segment = candidateAngles[
                    boundaries[waypointIndex] : boundaries[waypointIndex + 1] + 1
                ]

                for dimension in range(pointDimension):
                    peaks[outputIndex, waypointIndex, dimension], _ = calculateNumberOfPeaks(
                        segment[:, dimension]
                    )

                if np.all(peaks[outputIndex, waypointIndex] == 0):
                    classes[outputIndex, waypointIndex] = "stable"
                else:
                    classes[outputIndex, waypointIndex] = "unstable"

            if len(transitions) == 1 and numberOfWaypoints > 1:
                peaks[outputIndex, :, :] = -1
                classes[outputIndex, :] = "missing"

            outputIndex += 1

    return classes, peaks
