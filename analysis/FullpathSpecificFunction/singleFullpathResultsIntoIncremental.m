function [logFile, completed] = singleFullpathResultsIntoIncremental(vesselName, onServer, resultsPath, selectionType, experimentNum, reuseSavedResults, logFile)
% Process every generation of one FullWP experiment.
    if nargin < 6, reuseSavedResults = true; end

    resultsPath = char(resultsPath);
    vesselName = string(vesselName);
    selectionType = string(selectionType);
    completed = false;

    if isempty(regexp(char(selectionType),'^FullWP[0-9]+$','once'))
        error('Analysis:NotFullWP','Expected FullWP followed by a population size, got %s.',selectionType);
    end

    folder = fullfile(resultsPath,vesselName,selectionType+"-exNum"+string(experimentNum));
    if nargin < 7 || strlength(string(logFile)) == 0
        analysisFolder = fileparts(fileparts(mfilename('fullpath')));
        projectRoot = fileparts(analysisFolder);
        logFolder = fullfile(projectRoot,'analysisResults','logs','fullpath');
        if ~isfolder(logFolder)
            mkdir(logFolder);
        end
        logFile = fullfile(logFolder, ...
            vesselName+"-"+selectionType+"-exNum"+string(experimentNum)+".log");
        logHandle = fopen(logFile,'w');
        if logHandle < 0
            error('Analysis:LogOpen','Cannot reset FullWP log: %s',logFile);
        end
        fclose(logHandle);
    else
        logFile = char(logFile);
    end

    vesselInformation = loadShipSearchParameters(vesselName);
    missingFiles = false;
    for waypoint = 2:vesselInformation.numWaypoints+1
        filename = fullfile(folder,"WptIdx-resultsWpt-"+string(waypoint));
        missingFiles = missingFiles || ~isfile(filename+".mat") || ~isfile(filename+"-population.mat");
    end

    writeLog(logFile, ...
        'START %s experiment %d; reuseSavedResults=%d; processing all generations', ...
        selectionType, experimentNum, reuseSavedResults);
    if reuseSavedResults && ~missingFiles
        writeLog(logFile, 'SKIPPED: all waypoint files already exist');
        completed = true;
        return;
    end

    try
        if ~reuseSavedResults || ~isfile(fullfile(folder,'ObjectivesUnsplit.mat'))
            writeLog(logFile, 'Objectives: start');
            splitOjectivesPerExperiment(vesselName,experimentNum,resultsPath,selectionType,logFile);
            writeLog(logFile, 'Objectives: done');
        else
            writeLog(logFile, 'Objectives: reused existing ObjectivesUnsplit.mat');
        end

        classificationFile = fullfile(folder,'ResultsPathTypeUnSplit.mat');
        if ~reuseSavedResults || ~isfile(classificationFile)
            writeLog(logFile, 'Classification: start');
            calculateClassPerExperiment( ...
                vesselName,experimentNum,resultsPath,selectionType,logFile, ...
                reuseSavedResults);
            writeLog(logFile, 'Classification: done');
        else
            writeLog(logFile, 'Classification: reused existing ResultsPathTypeUnSplit.mat');
        end

        writeLog(logFile, 'Waypoint files: start');
        splitPerWaypoint(vesselName,experimentNum,"none",resultsPath,selectionType,reuseSavedResults,logFile);
        writeLog(logFile, 'Waypoint files: done');
        writeLog(logFile, 'COMPLETED %s experiment %d', selectionType, experimentNum);
        completed = true;
    catch exception
        writeLog(logFile, 'FAILED %s experiment %d: %s', selectionType, experimentNum, exception.message);
        rethrow(exception);
    end
end

function splitOjectivesPerExperiment(vesselName, experimentNum, resultsPath, selectionType, logFile)
    folder = fullfile(resultsPath,vesselName,selectionType+"-exNum"+string(experimentNum));
    generationFiles = analysisGenerationFiles(folder);
    numGenerations = numel(generationFiles);
    if numGenerations == 0
        error('No FullWP population generations found in %s.',folder);
    end
    maxValueCONST = 999999999;

    consMatrix = [];
    decsMatrix = [];
        

    vesselInformation = loadShipSearchParameters(vesselName);
    initialWpts = reshape(vesselInformation.initialPoints, [vesselInformation.pointDimension, vesselInformation.numWaypoints]);

    % start my making a matrix that splits each waypoint
    distancesFromInitialAllIndividuals = []; 
    subPathDistanceMatrixAllIndividuals = [];
    for gen = 1:numGenerations
        writeLog(logFile, 'Objectives generation %d/%d', gen, numGenerations);
        filelocation = fullfile(folder,strrep(generationFiles(gen).name,'-population-','-paths-'));
        load(filelocation, "missingPathLabel", "subPathDistanceMatrix", "timestamps","paths");
        filelocation = fullfile(folder,generationFiles(gen).name);
        load(filelocation, "Population");
        decs = Population.decs;
        consMatrix = [consMatrix; Population.cons];
        decsMatrix = [decsMatrix; Population.decs];
        

        individualsubPathDistanceMatrix = subPathDistanceMatrix;

        for individual = 1:size(Population.decs,1)
            %subPath = paths(string(individual));
            

            individualDistance = [];
            individualWpts = reshape(decs(individual,:), [vesselInformation.pointDimension, vesselInformation.numWaypoints]);
            for wptIndex = 1:vesselInformation.numWaypoints
                individualDistance = [individualDistance pdist2(individualWpts(:,wptIndex)',initialWpts(:,wptIndex)','euclidean')];

            end
            
            distancesFromInitialAllIndividuals = [distancesFromInitialAllIndividuals; individualDistance];
        
        end
        subPathDistanceMatrixAllIndividuals = [subPathDistanceMatrixAllIndividuals individualsubPathDistanceMatrix];

    end
    size(subPathDistanceMatrixAllIndividuals)
    filepath = append(resultsPath,  "/", vesselName, "/", selectionType, "-exNum", string(experimentNum), "/ObjectivesUnsplit")
    if ~exist(fileparts(char(filepath)), 'dir')
        mkdir(fileparts(char(filepath)));
    end
    writeLog(logFile, 'Saving objectives: %s', char(filepath));
    save(filepath, "subPathDistanceMatrixAllIndividuals", "distancesFromInitialAllIndividuals", "decsMatrix","consMatrix")
    writeLog(logFile, 'Objectives save complete');

    

end

function calculateClassPerExperiment(vesselName, experimentNum, resultsPath, selectionType, logFile, reuseSavedResults)
    % Legacy fixed-hour and fixed-individual cutoffs are intentionally disabled.
    % runAnalysis derives FullWP time cutoffs later in addTimeLimitedFullWP
    % from the measured runtime of the selected incremental experiments.
    usePython = true;
    folder = fullfile(resultsPath,vesselName,selectionType+"-exNum"+string(experimentNum));
    generationFiles = analysisGenerationFiles(folder);
    numGenerations = numel(generationFiles);
    if numGenerations == 0
        error('No FullWP population generations found in %s.',folder);
    end
    vesselInformation = loadShipSearchParameters(vesselName);
    checkpointFile = fullfile(folder,'ResultsPathTypeUnSplit-checkpoint.mat');
    completedGeneration = 0;
    numPeaksMatrix = [];
    individualClassMatrix = [];
    lastTimestamps = [];

    if reuseSavedResults && isfile(checkpointFile)
        checkpoint = load(checkpointFile, ...
            'completedGeneration','numPeaksMatrix','individualClassMatrix', ...
            'lastTimestamps','checkpointSelectionType','checkpointExperimentNum', ...
            'checkpointNumGenerations');
        if string(checkpoint.checkpointSelectionType) ~= selectionType || ...
                checkpoint.checkpointExperimentNum ~= experimentNum || ...
                checkpoint.checkpointNumGenerations ~= numGenerations
            error('Analysis:CheckpointIdentity', ...
                'Classification checkpoint does not match this experiment.');
        end
        completedGeneration = checkpoint.completedGeneration;
        numPeaksMatrix = checkpoint.numPeaksMatrix;
        individualClassMatrix = checkpoint.individualClassMatrix;
        lastTimestamps = checkpoint.lastTimestamps;
        writeLog(logFile,'Resuming classification after generation %d',completedGeneration);
    end

    if completedGeneration > numGenerations
        error('Analysis:CheckpointGeneration', ...
            'Checkpoint generation %d exceeds available generation count %d.', ...
            completedGeneration,numGenerations);
    end

    if usePython
        writeLog(logFile, 'Python import: start');
        projectRoot = fileparts(which('setupProject.m'));
        pythonScriptPath = fullfile(projectRoot,'analysis');
        if count(py.sys.path,pythonScriptPath) == 0
            insert(py.sys.path,int32(0),pythonScriptPath);
        end
        peak_analysis = py.importlib.import_module('calculate_number_of_peaks');
        py.importlib.reload(peak_analysis);
        pythonGc = py.importlib.import_module('gc');
        writeLog(logFile, 'Python import: done');
    else
        peak_analysis = false;
        pythonGc = false;
    end

    for gen = completedGeneration+1:numGenerations
        writeLog(logFile, 'Classification generation %d/%d', gen, numGenerations);
        filelocation = fullfile(folder,strrep(generationFiles(gen).name,'-population-','-paths-'));
        load(filelocation, "timestamps","paths");
        filelocation = fullfile(folder,generationFiles(gen).name);
        load(filelocation, "Population");

        for individual = 1:size(Population.decs,1)
            writeLog(logFile, 'Classification generation %d/%d, candidate %d/%d', ...
                gen, numGenerations, individual, size(Population.decs,1));
            individualClassList = [];
            numPeaksList = [];

            pathInfo = paths(string(individual));
            transitionIndices = [1; pathInfo('transitionIndices')];
            fullpathAngles = pathInfo('angles');
            for wptIndex = 1:length(pathInfo('transitionIndices'))
                angles = fullpathAngles( ...
                    transitionIndices(wptIndex,:):transitionIndices(wptIndex+1,:),:);
                individualNumAngles = [];
                for angIdx = 1:vesselInformation.pointDimension
                    individualNumAngles = [individualNumAngles; ...
                        calculateNumberOfPeaks(angles(:,angIdx),usePython,peak_analysis)];
                end

                if all(individualNumAngles == 0)
                    individualClass = "stable";
                else
                    individualClass = "unstable";
                end
                individualClassList = [individualClassList individualClass];
                numPeaksList = [numPeaksList individualNumAngles];
            end

            if length(pathInfo('transitionIndices')) < vesselInformation.numWaypoints
                if isscalar(pathInfo('transitionIndices'))
                    numPeaksList = -1*ones( ...
                        vesselInformation.pointDimension,vesselInformation.numWaypoints);
                    individualClassList = repmat( ...
                        "missing",1,vesselInformation.numWaypoints);
                else
                    missingWaypointCount = vesselInformation.numWaypoints ...
                        - length(pathInfo('transitionIndices'));
                    numPeaksList = [numPeaksList ...
                        -1*ones(vesselInformation.pointDimension,missingWaypointCount)];
                    individualClassList = [individualClassList ...
                        repmat("missing",1,missingWaypointCount)];
                end
            end

            numPeaksMatrix = [numPeaksMatrix; numPeaksList];
            individualClassMatrix = [individualClassMatrix; individualClassList];
        end

        completedGeneration = gen;
        lastTimestamps = timestamps;
        checkpointSelectionType = selectionType;
        checkpointExperimentNum = experimentNum;
        checkpointNumGenerations = numGenerations;
        saveClassificationCheckpoint(checkpointFile,completedGeneration, ...
            numPeaksMatrix,individualClassMatrix,lastTimestamps, ...
            checkpointSelectionType,checkpointExperimentNum,checkpointNumGenerations);

        clear paths Population pathInfo transitionIndices fullpathAngles angles
        clear individualNumAngles individualClassList numPeaksList
        if usePython
            pythonGc.collect();
        end
        residentMB = currentResidentMemoryMB();
        if isfinite(residentMB)
            writeLog(logFile,'Generation %d checkpoint saved; MATLAB RSS %.1f MiB', ...
                gen,residentMB);
        else
            writeLog(logFile,'Generation %d checkpoint saved',gen);
        end
    end

    timestamps = lastTimestamps;
    filepathBase = fullfile(folder,'ResultsPathTypeUnSplit.mat');
    writeLog(logFile, 'Saving classification: %s', filepathBase);
    save(filepathBase,"individualClassMatrix","numPeaksMatrix","timestamps")
    writeLog(logFile, 'Classification save complete');
end

function saveClassificationCheckpoint(checkpointFile,completedGeneration, ...
        numPeaksMatrix,individualClassMatrix,lastTimestamps, ...
        checkpointSelectionType,checkpointExperimentNum,checkpointNumGenerations)
    temporaryFile = fullfile(fileparts(checkpointFile), ...
        'ResultsPathTypeUnSplit-checkpoint-updating.mat');
    save(temporaryFile,'completedGeneration','numPeaksMatrix', ...
        'individualClassMatrix','lastTimestamps','checkpointSelectionType', ...
        'checkpointExperimentNum','checkpointNumGenerations','-v7');
    [saved,message] = movefile(temporaryFile,checkpointFile,'f');
    if ~saved
        error('Analysis:CheckpointWrite','%s',message);
    end
end

function residentMB = currentResidentMemoryMB()
    residentMB = NaN;
    statusFile = '/proc/self/status';
    if ~isfile(statusFile)
        return;
    end
    status = fileread(statusFile);
    token = regexp(status,'VmRSS:\\s+(\\d+)\\s+kB','tokens','once');
    if ~isempty(token)
        residentMB = str2double(token{1})/1024;
    end
end

function splitPerWaypoint(vesselName,experimentNum, limit, resultsPath, selectionType, reuseSavedResults, logFile)
    maxValueCONST = 999999999;
    vesselInformation = loadShipSearchParameters(vesselName);
    filepath = append(resultsPath,  "/", vesselName, "/", selectionType, "-exNum", string(experimentNum), "/ResultsPathTypeUnSplit");
    load(filepath,"individualClassMatrix", "numPeaksMatrix", "timestamps")
    filepath = append(resultsPath,  "/", vesselName, "/", selectionType, "-exNum", string(experimentNum), "/ObjectivesUnsplit");
    load(filepath, "subPathDistanceMatrixAllIndividuals", "distancesFromInitialAllIndividuals",  "decsMatrix","consMatrix")

    prevObjectives = [];
    decsIndex = 1;

    if limit ~= "none"
        error('Analysis:ObsoleteFullWPLimit', ...
            'Legacy fixed FullWP limits are disabled; use addTimeLimitedFullWP.');
    end
    filepathBase = append(resultsPath,  "/", vesselName, "/", selectionType, ...
        "-exNum", string(experimentNum), "/WptIdx-resultsWpt-");

   
    %for wptIndex = 1:size(individualClassMatrix,2)-1
    for wptIndex = 1:size(individualClassMatrix,2)
        writeLog(logFile, 'Waypoint %d/%d: start', wptIndex, size(individualClassMatrix,2));
        individualClassMatrixWpt = individualClassMatrix(:,wptIndex);
        numPeaksMatrixWpt = reshape(numPeaksMatrix(:,wptIndex),vesselInformation.pointDimension,[]);

        missingFlagCategory = individualClassMatrixWpt == "missing";

        distancesWpt = sum(distancesFromInitialAllIndividuals(:,1:wptIndex),2)/wptIndex;
          

        subPathDistanceMatrixWpt = subPathDistanceMatrixAllIndividuals(1:wptIndex,:);
        subPathDistanceMatrixObjectives = zeros(size(subPathDistanceMatrixAllIndividuals(wptIndex,:)));
        [missingPathsFlag, nonMissingPathsFlag] = getIndexesOfMissingPaths(subPathDistanceMatrixAllIndividuals(wptIndex,:)');
        missingPathsFlag = missingPathsFlag | missingFlagCategory;
        nonMissingPathsFlag = ~missingPathsFlag;


        %missingPathsFlagsMatrix = [missingPathsFlagsMatrix missingPathsFlag]
        %if sum(missingPathsFlag>0)
            %wptIndex:
            %missingPathsFlag

        %end
        indexOfMissingPaths = find(missingPathsFlag);
        indexesOfNonMissingPaths = find(nonMissingPathsFlag);
        
        if isempty(prevObjectives)
            prevObjectives = zeros(size(subPathDistanceMatrixWpt));
        end
        
        if ~isempty(indexesOfNonMissingPaths)
            if wptIndex == 1
                subPathDistanceMatrixObjectives(indexesOfNonMissingPaths) =  subPathDistanceMatrixWpt(:,indexesOfNonMissingPaths);

            else
                subPathDistanceMatrixObjectives(indexesOfNonMissingPaths) =  mean(subPathDistanceMatrixWpt(:,indexesOfNonMissingPaths))';
            end
        end
        if ~isempty(indexOfMissingPaths)            
            subPathDistanceMatrixObjectives(indexOfMissingPaths) = -maxValueCONST*ones(size(indexOfMissingPaths));
        end
        subPathDistanceMatrixWpt = -subPathDistanceMatrixObjectives;
        objs = [subPathDistanceMatrixWpt; distancesWpt']';
        prevObjectives = objs;
        
        decs = decsMatrix(:,decsIndex:(decsIndex+vesselInformation.pointDimension-1));
        finalPopulation = SOLUTION(decs,objs, consMatrix);
        decsIndex = decsIndex+ vesselInformation.pointDimension;

        filepath = append(filepathBase,string(wptIndex+1),"-population");
        if ~exist(fileparts(char(filepath)), 'dir')
            mkdir(fileparts(char(filepath)));
        end
        if ~reuseSavedResults || ~isfile(filepath+".mat")
            save(filepath, "finalPopulation","distancesWpt","subPathDistanceMatrixWpt", "prevObjectives", "missingPathsFlag")
        end

        
        filepath = append(filepathBase,string(wptIndex+1));
        if ~exist(fileparts(char(filepath)), 'dir')
            mkdir(fileparts(char(filepath)));
        end
        if ~reuseSavedResults || ~isfile(filepath+".mat")
            save(filepath, "finalPopulation","distancesWpt","subPathDistanceMatrixWpt","individualClassMatrixWpt","numPeaksMatrixWpt", "timestamps")
        end
        writeLog(logFile, 'Waypoint %d: complete', wptIndex);

        
    end

    
end

function writeLog(logFile, formatSpec, varargin)
% Append and close every line so progress survives MATLAB or server failure.
    logFolder = fileparts(char(logFile));
    if ~isfolder(logFolder)
        mkdir(logFolder);
    end
    fid = fopen(logFile,'a');
    if fid < 0
        error('Analysis:LogOpen','Cannot open FullWP log: %s',logFile);
    end
    closeFile = onCleanup(@() fclose(fid));
    timestamp = char(datetime('now','TimeZone','UTC','Format','yyyy-MM-dd HH:mm:ss.SSS'));
    fprintf(fid,'[%s UTC] ',timestamp);
    fprintf(fid,formatSpec,varargin{:});
    fprintf(fid,'\n');
end
