from pathlib import Path

import h5py
import numpy as np


def loadExportedExperiment(exportPath, vesselName, approach, experimentNumber):
    filename = (
        Path(exportPath)
        / vesselName
        / approach
        / f"experiment-{experimentNumber}.h5"
    )

    experiment = {
        "vesselName": vesselName,
        "approach": approach,
        "experimentNumber": experimentNumber,
        "waypoints": {},
    }

    with h5py.File(filename, "r") as source:
        experiment["pointDimension"] = int(
            np.asarray(source.attrs["pointDimension"]).reshape(-1)[0]
        )
        experiment["numWaypoints"] = int(
            np.asarray(source.attrs["numWaypoints"]).reshape(-1)[0]
        )
        pythonWaypoints = bool(
            source.attrs.get("pythonProcessedWaypoints", False)
        )
        if "fullSearchTime" in source.attrs:
            experiment["fullSearchTime"] = float(
                np.asarray(source.attrs["fullSearchTime"]).reshape(-1)[0]
            )

        if "waypoints" not in source:
            return experiment

        for waypointName, waypointGroup in source["waypoints"].items():
            def read(name):
                values = waypointGroup[name][:]
                if pythonWaypoints:
                    return values
                return values.transpose()

            waypoint = {
                "decisions": read("decisions"),
                "objectives": read("objectives"),
                "constraints": read("constraints"),
                "referenceWaypoint": read("referenceWaypoint").reshape(-1),
            }

            for name in (
                "timestamps",
                "classes",
                "numberOfPeaks",
                "distances",
                "reachedWaypoint",
                "angleOffsets",
                "angles",
            ):
                if name in waypointGroup:
                    values = read(name)
                    if name == "classes":
                        values = [
                            bytes(row).decode("utf-8").strip()
                            for row in values
                        ]
                    waypoint[name] = values

            experiment["waypoints"][int(waypointName)] = waypoint

    return experiment


def loadFullpathGenerations(exportPath, vesselName, approach, experimentNumber):
    filename = (
        Path(exportPath)
        / vesselName
        / approach
        / f"experiment-{experimentNumber}.h5"
    )
    generations = []

    with h5py.File(filename, "r") as source:
        referenceWaypoints = source["referenceWaypoints"][:].transpose()
        for _, group in sorted(
            source["fullpath/generations"].items(),
            key=lambda item: int(item[0]),
        ):
            generations.append(
                {
                    name: group[name][:].transpose()
                    for name in (
                        "decisions",
                        "objectives",
                        "constraints",
                        "subPathDistances",
                        "timestamps",
                        "angles",
                        "angleOffsets",
                        "transitionIndices",
                        "transitionOffsets",
                    )
                }
            )

    return filename, generations, referenceWaypoints


def writeProcessedFullpath(filename, waypoints):
    with h5py.File(filename, "a") as destination:
        destination.attrs["pythonProcessedWaypoints"] = True
        if "waypoints" in destination:
            del destination["waypoints"]

        for waypointNumber, waypoint in waypoints.items():
            group = destination.require_group(f"waypoints/{waypointNumber}")

            for name, values in waypoint.items():
                if name == "classes":
                    values = np.asarray(values, dtype="S8")
                group.create_dataset(name, data=values)
