import pickle
from pathlib import Path

from .analysisVesselFolder import analysisVesselFolder


def saveAnalysisResults(analysisRoot, vesselName, dataset, values):
    folder = analysisVesselFolder(analysisRoot, vesselName) / "results"
    folder.mkdir(parents=True, exist_ok=True)

    filename = folder / f"{dataset}.pkl"
    with filename.open("wb") as destination:
        pickle.dump(values, destination, protocol=pickle.HIGHEST_PROTOCOL)

    return filename
