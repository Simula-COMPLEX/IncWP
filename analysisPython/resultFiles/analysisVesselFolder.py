from pathlib import Path


def analysisVesselFolder(analysisRoot, vesselName):
    return Path(analysisRoot) / vesselName
