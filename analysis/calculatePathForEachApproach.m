function calculatePathForEachApproach(vesselName, resultsPath, analysisPath, reuseSavedResults)
    if nargin < 4
        reuseSavedResults = true;
    end
    resultsPath = char(resultsPath);
    analysisPath = char(analysisPath);

    experimentInfoMap = loadExperimentsStatus(vesselName);
    for approach = string(experimentInfoMap.keys())
        if endsWith(approach,"_TimeCutoff")
            remove(experimentInfoMap,approach);
        end
    end

    baseResultsPath = analysisVesselFolder(analysisPath, vesselName);
    if ~isfolder(baseResultsPath)
        mkdir(baseResultsPath);
    end

    if reuseSavedResults && analysisResultStatus(baseResultsPath,'classification')
        fprintf('Using saved classification results.\n');
        return;
    end

    % Classify paths
    display("Currently classifying paths")
    selectionTypeClassification = calculatePathClassification(vesselName, experimentInfoMap, resultsPath, reuseSavedResults);
    values = struct('selectionTypeClassification',selectionTypeClassification, ...
        'experimentInfoMap',experimentInfoMap);
    saveAnalysisResults(baseResultsPath,'classification',values);
end
