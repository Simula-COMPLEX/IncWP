def loadExperimentsStatus(vesselName):
    if vesselName == "remus100":
        experiments = {
            "IncWP_KP": [1],
            "IncWP_Rnd": [],
            "RandomSearch": [],
            "IncWP_Unst": [],
            "IncWP_Prox": [],
            "IncWP_K2Means": [],
            "IncWP_K3Means": [],
            "IncWP_K5Means": [],
            "FullWP10": [1, 2],
            "FullWP50": [],
            "FullWP100": [],
        }

    elif vesselName == "nspauv":
        experiments = {
            "IncWP_KP": list(range(1, 31)),
            "IncWP_Rnd": list(range(1, 31)),
            "RandomSearch": list(range(1, 31)),
            "IncWP_Unst": list(range(1, 31)),
            "IncWP_Prox": list(range(1, 31)),
            "IncWP_K2Means": [],
            "IncWP_K3Means": list(range(1, 31)),
            "IncWP_K5Means": [],
            "FullWP10": list(range(1, 6)),
            "FullWP50": list(range(1, 5)),
            "FullWP100": [],
        }

    elif vesselName == "mariner":
        experiments = {
            "IncWP_KP": list(range(1, 31)),
            "IncWP_Rnd": list(range(1, 31)),
            "RandomSearch": list(range(1, 31)),
            "IncWP_Unst": list(range(1, 31)),
            "IncWP_Prox": list(range(1, 31)),
            "IncWP_K2Means": [],
            "IncWP_K3Means": list(range(1, 31)),
            "IncWP_K5Means": [],
            "FullWP10": list(range(1, 6)),
            "FullWP50": [1],
            "FullWP100": [],
        }

    else:
        raise ValueError(f"Unknown vessel: {vesselName}")

    if "FullWP10" in experiments:
        experiments["FullWP10_TimeCutoff"] = experiments["FullWP10"].copy()

    if "FullWP50" in experiments:
        experiments["FullWP50_TimeCutoff"] = experiments["FullWP50"].copy()

    if "FullWP100" in experiments:
        experiments["FullWP100_TimeCutoff"] = experiments["FullWP100"].copy()

    return experiments
