import argparse
import logging
from pathlib import Path

from .FullpathSpecificFunction.addTimeLimitedFullWP import addTimeLimitedFullWP
from .calculatePathForEachApproach import calculatePathForEachApproach
from .calculateTimeUsageForEachApproach import calculateTimeUsageForEachApproach
from .extractRawMetrics import extractRawMetrics
from .metric.calculateMetrics import calculateMetrics
from .resultFiles.combineAnalysisResults import combineAnalysisResults


def runAnalysis(
    vesselName,
    resultsPath,
    analysisPath,
    timeLimitPolicy="averageIncremental",
    reuseSavedResults=True,
    makePlots=False,
):
    analysisPath = Path(analysisPath)
    logFolder = analysisPath / "logs"
    logFolder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=logFolder / f"runAnalysis-{vesselName}.log",
        filemode="w",
        level=logging.INFO,
        format="[%(asctime)s UTC] %(message)s",
    )

    logging.info("runAnalysis started for %s", vesselName)
    logging.info("Overwrite saved results: %s", not reuseSavedResults)

    logging.info("Approach paths: start")
    calculatePathForEachApproach(
        vesselName,
        resultsPath,
        analysisPath,
        reuseSavedResults,
    )
    logging.info("Approach paths: done")

    logging.info("Time usage: start")
    calculateTimeUsageForEachApproach(
        vesselName,
        resultsPath,
        analysisPath,
        reuseSavedResults,
    )
    logging.info("Time usage: done")

    logging.info("Raw metrics: start")
    extractRawMetrics(
        vesselName,
        resultsPath,
        analysisPath,
        reuseSavedResults,
    )
    logging.info("Raw metrics: done")

    if timeLimitPolicy != "none":
        logging.info("Time-limited FullWP: start")
        addTimeLimitedFullWP(
            vesselName,
            resultsPath,
            analysisPath,
            timeLimitPolicy,
            reuseSavedResults,
        )
        logging.info("Time-limited FullWP: done")

    combinedFile = analysisPath / vesselName / "results" / "combinedResults.pkl"
    if not reuseSavedResults or not combinedFile.is_file():
        combineAnalysisResults(
            vesselName,
            analysisPath,
            includeTimeLimited=timeLimitPolicy != "none",
        )

    logging.info("Metrics: start")
    calculateMetrics(
        vesselName,
        analysisPath,
        reuseSavedResults,
    )
    logging.info("Metrics: done")

    if makePlots:
        from .displayFunctions.displayCalculatedMetricsRelevant import (
            displayCalculatedMetricsRelevant,
        )

        logging.info("Plots: start")
        displayCalculatedMetricsRelevant(vesselName, analysisPath)
        logging.info("Plots: done")

    logging.info("runAnalysis completed for %s", vesselName)


def main():
    projectRoot = Path(__file__).resolve().parent.parent

    parser = argparse.ArgumentParser()
    parser.add_argument("vesselName")
    parser.add_argument(
        "resultsPath",
        nargs="?",
        default=projectRoot / "experimentsData",
    )
    parser.add_argument(
        "analysisPath",
        nargs="?",
        default=projectRoot / "analysisPythonResults",
    )
    parser.add_argument(
        "--time-limit-policy",
        default="averageIncremental",
        choices=(
            "perApproach",
            "slowestIncremental",
            "averageIncremental",
            "none",
        ),
    )
    parser.set_defaults(reuse_saved_results=True)
    parser.add_argument(
        "--overwrite",
        dest="reuse_saved_results",
        action="store_false",
        help="replace saved experiment, approach and combined results",
    )
    parser.add_argument(
        "--recalculate",
        dest="reuse_saved_results",
        action="store_false",
        help="alias for --overwrite",
    )
    parser.add_argument("--make-plots", action="store_true")
    arguments = parser.parse_args()

    runAnalysis(
        arguments.vesselName,
        arguments.resultsPath,
        arguments.analysisPath,
        arguments.time_limit_policy,
        arguments.reuse_saved_results,
        arguments.make_plots,
    )


if __name__ == "__main__":
    main()
