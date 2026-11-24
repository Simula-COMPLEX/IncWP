function analysisPath = runAnalysis(vesselName, dataPath, timeLimitPolicy, reuseSavedResults, makePlots)
    % Run the complete analysis pipeline for one vessel.
    % vesselName: "mariner", "remus100" or "nspauv".
    % dataPath: experiment root folder; defaults to experimentsData.
    % timeLimitPolicy: "averageIncremental", "slowestIncremental",
    %                  "perApproach" or "none".
    % reuseSavedResults: true reuses analysis results; false recalculates them.
    % makePlots: true creates plots after calculating metrics.

    if nargin < 5
        makePlots = false;
    end
    if nargin < 4
        reuseSavedResults = true;
    end
    if nargin < 3
        timeLimitPolicy = "averageIncremental";
    end

    timeLimitPolicy = string(validatestring(timeLimitPolicy, ...
        {'perApproach', 'slowestIncremental', 'averageIncremental', 'none'}));


    % Paths

    projectRoot = fileparts(fileparts(mfilename('fullpath')));

    if nargin < 2 || isempty(dataPath)
        dataPath = fullfile(projectRoot,"experimentsData");
    end

    dataPath = char(dataPath);
    analysisPath = fullfile(projectRoot,"analysisResults");
    baseResultsPath = analysisVesselFolder(analysisPath,vesselName);


    % Temporary progress log

    logFolder = fullfile(analysisPath,"logs");

    if ~isfolder(logFolder)
        mkdir(logFolder);
    end

    analysisLogFile = fullfile(logFolder, ...
        "runAnalysis-"+string(vesselName)+".log");

    logHandle = fopen(analysisLogFile,'w');
    fclose(logHandle);

    writeAnalysisLog(analysisLogFile,'runAnalysis started for %s',vesselName);


    % 1. Convert FullWP results into per-waypoint results

    writeAnalysisLog(analysisLogFile,'FullWP preparation: start');
    FullpathResultsIntoIncremental(vesselName,false,dataPath,reuseSavedResults);
    writeAnalysisLog(analysisLogFile,'FullWP preparation: done');


    % 2. Collect paths for every approach

    writeAnalysisLog(analysisLogFile,'Approach paths: start');
    calculatePathForEachApproach(vesselName,dataPath,analysisPath,reuseSavedResults);
    writeAnalysisLog(analysisLogFile,'Approach paths: done');


    % 3. Calculate experiment time usage

    writeAnalysisLog(analysisLogFile,'Time usage: start');
    calculateTimeUsageForEachApproach(vesselName,dataPath,analysisPath,reuseSavedResults);
    writeAnalysisLog(analysisLogFile,'Time usage: done');


    % 4. Extract the raw values used by the metrics

    writeAnalysisLog(analysisLogFile,'Raw metrics: start');
    extractRawMetrics(vesselName,dataPath,analysisPath,reuseSavedResults);
    writeAnalysisLog(analysisLogFile,'Raw metrics: done');


    % 5. Apply the selected FullWP time limit

    if timeLimitPolicy ~= "none"
        writeAnalysisLog(analysisLogFile,'Time-limited FullWP: start');

        addTimeLimitedFullWP( ...
            vesselName,dataPath,analysisPath,timeLimitPolicy,reuseSavedResults);

        writeAnalysisLog(analysisLogFile,'Time-limited FullWP: done');
    end


    % 6. Combine the processed results

    combinedFile = fullfile(baseResultsPath,'combinedResults.mat');

    if ~reuseSavedResults || ~isfile(combinedFile)
        combinedResults = loadAnalysisResults(baseResultsPath,'candidates', ...
            'IncludeTimeLimited',timeLimitPolicy ~= "none");

        save(combinedFile,'-struct','combinedResults');
    end


    % 7. Calculate metrics

    writeAnalysisLog(analysisLogFile,'Metrics: start');
    calculateMetrics(vesselName,dataPath,analysisPath,reuseSavedResults);
    writeAnalysisLog(analysisLogFile,'Metrics: done');


    % 8. Create plots when requested

    if makePlots
        writeAnalysisLog(analysisLogFile,'Plots: start');
        displayCalculatedMetricsRelevant(vesselName,analysisPath);
        writeAnalysisLog(analysisLogFile,'Plots: done');
    end


    writeAnalysisLog(analysisLogFile,'runAnalysis completed for %s',vesselName);
end


function writeAnalysisLog(logFile,formatSpec,varargin)
    logHandle = fopen(logFile,'a');

    timestamp = char(datetime('now','TimeZone','UTC', ...
        'Format','yyyy-MM-dd HH:mm:ss.SSS'));

    fprintf(logHandle,'[%s UTC] ',timestamp);
    fprintf(logHandle,formatSpec,varargin{:});
    fprintf(logHandle,'\n');

    fclose(logHandle);
end
