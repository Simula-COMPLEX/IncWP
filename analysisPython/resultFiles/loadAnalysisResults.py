import pickle

from .analysisVesselFolder import analysisVesselFolder


def loadAnalysisResults(analysisRoot, vesselName, dataset):
    filename = (
        analysisVesselFolder(analysisRoot, vesselName)
        / "results"
        / f"{dataset}.pkl"
    )

    with filename.open("rb") as source:
        return pickle.load(source)
