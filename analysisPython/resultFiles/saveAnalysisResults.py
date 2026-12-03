import pickle
from pathlib import Path

from .analysisVesselFolder import analysisVesselFolder


def saveAnalysisResults(analysisRoot, vesselName, dataset, values):
    folder = analysisVesselFolder(analysisRoot, vesselName) / "results"
    folder.mkdir(parents=True, exist_ok=True)

    filename = folder / f"{dataset}.pkl"
    temporary = folder / f".{dataset}.pkl.tmp"
    with temporary.open("wb") as destination:
        pickle.dump(values, destination, protocol=pickle.HIGHEST_PROTOCOL)
    temporary.replace(filename)

    return filename


def saveApproachResults(
    analysisRoot,
    vesselName,
    approach,
    dataset,
    values,
):
    folder = (
        analysisVesselFolder(analysisRoot, vesselName)
        / "approaches"
        / approach
    )
    folder.mkdir(parents=True, exist_ok=True)

    filename = folder / f"{dataset}.pkl"
    temporary = folder / f".{dataset}.pkl.tmp"
    with temporary.open("wb") as destination:
        pickle.dump(values, destination, protocol=pickle.HIGHEST_PROTOCOL)
    temporary.replace(filename)

    return filename
