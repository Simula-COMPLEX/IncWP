function FullpathResultsIntoIncremental(vesselName, onServer, resultsPath, reuseSavedResults)
% Dispatch selected FullWP experiments to the single-experiment processor.
    if nargin < 4, reuseSavedResults = true; end
    if nargin < 3 || strlength(string(resultsPath)) == 0
        error("FullpathResultsIntoIncremental needs a resultsPath so it does not accidentally overwrite ExperimentsResults.")
    end

    experimentInfoMap = loadExperimentsStatus(vesselName);
    for selectionType = string(experimentInfoMap.keys())
        if isempty(regexp(char(selectionType),'^FullWP[0-9]+$','once'))
            continue;
        end
        for experimentNum = experimentInfoMap(selectionType)
            singleFullpathResultsIntoIncremental( ...
                vesselName,onServer,resultsPath,selectionType,experimentNum,reuseSavedResults);
        end
    end
end
