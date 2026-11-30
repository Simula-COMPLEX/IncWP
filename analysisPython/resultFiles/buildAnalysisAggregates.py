import numpy as np


def buildAnalysisAggregates(approachSortedInfoMap, experimentInfoMap):
    approachDataMap = {}
    combinedsolutionsMap = {}

    for approach, experimentNumbers in experimentInfoMap.items():
        waypointData = {}

        for waypoint, experiments in approachSortedInfoMap[approach].items():
            objectives = []
            decisions = []
            constraints = []
            classes = []
            timestamps = []
            endTimes = []

            for number in experimentNumbers:
                data = experiments[number]
                objectives.append(np.asarray(data["objectives,"]))
                decisions.append(np.asarray(data["decisions"]))
                constraints.append(np.asarray(data["constraints"]))
                classes.append(np.asarray(data["classes"]).reshape(-1))
                times = np.asarray(data["timestamp"]).reshape(-1)
                timestamps.append(times)

                if "endTime" in data:
                    endTimes.append(float(data["endTime"]))
                elif len(times) == 0:
                    endTimes.append(0.0)
                else:
                    endTimes.append(float(times[-1]))

            objectives = np.concatenate(objectives, axis=0)
            decisions = np.concatenate(decisions, axis=0)
            constraints = np.concatenate(constraints, axis=0)
            classes = np.concatenate(classes, axis=0)
            timestamps = np.concatenate(timestamps, axis=0)
            missing = (
                (np.abs(objectives[:, 0]) > 1e8)
                | ~np.all(np.isfinite(objectives), axis=1)
            )

            waypointData[waypoint] = {
                "objectives": objectives,
                "contraints": constraints,
                "decisions": decisions,
                "timestamp": timestamps,
                "missingPathsFlag": missing,
                "classes": classes,
                "approachTimeExperiments": np.asarray(endTimes),
                "experimentsnumList": np.asarray(experimentNumbers),
            }

            combined = combinedsolutionsMap.setdefault(
                waypoint,
                {"objs": [], "decs": [], "cons": [], "missingFlag": []},
            )
            combined["objs"].append(objectives)
            combined["decs"].append(decisions)
            combined["cons"].append(constraints)
            combined["missingFlag"].append(missing)

        approachDataMap[approach] = waypointData

    waypointRangesMap = {}

    for waypoint, combined in combinedsolutionsMap.items():
        for key in ("objs", "decs", "cons", "missingFlag"):
            combined[key] = np.concatenate(combined[key], axis=0)

        objectives = combined["objs"]
        missing = combined["missingFlag"]
        valid = objectives[~missing]
        proximity = objectives[np.isfinite(objectives[:, 1]), 1]
        ranges = np.full(6, np.nan)

        if len(valid):
            ranges[:4] = [
                np.max(valid[:, 0]),
                np.max(valid[:, 1]),
                np.min(valid[:, 0]),
                np.min(valid[:, 1]),
            ]

        if len(proximity):
            ranges[4:] = [np.max(proximity), np.min(proximity)]

        waypointRangesMap[waypoint] = ranges

    return approachDataMap, waypointRangesMap, combinedsolutionsMap
