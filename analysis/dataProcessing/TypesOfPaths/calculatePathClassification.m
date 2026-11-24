function [selectionTypeClassification, distancesIntervall] = calculatePathClassification(vesselName, experimentInfoMap, resultsPath, reuseSavedResults)
    % Input:
    %   vesselName: vessel identifier such as "remus100".
    %   experimentInfoMap: containers.Map from selection type to experiment numbers.
    %   resultsPath: root folder containing experiment result folders.
    %
    % Output:
    %   selectionTypeClassification: selection type -> experiment -> classification data.
    %   distancesIntervall: min/max waypoint-distance range across all experiments.
    if nargin < 4
        reuseSavedResults = true;
    end
    resultsPath = char(resultsPath);

    projectRoot = fileparts(which('setupProject.m'));
    pythonScriptPath = fullfile(projectRoot, 'analysis');
    if count(py.sys.path, pythonScriptPath) == 0
        insert(py.sys.path, int32(0), pythonScriptPath);
    end
    peak_analysis = py.importlib.import_module('calculate_number_of_peaks');
    py.importlib.reload(peak_analysis);

    vesselInformation = loadShipSearchParameters(vesselName);
    numWaypoints = vesselInformation.numWaypoints+1;

    % These maps are keyed by selection type, then by experiment number,
    % and later by waypoint index inside each experiment entry.
    selectionTypeClassification = containers.Map();
    distancesIntervall = [inf 0].*ones(numWaypoints-1,1);
    selectionNames = string(experimentInfoMap.keys());

    % Classify each experiment and track the global distance range per waypoint.
    for selectionTypeIdx = 1:length(selectionNames)
        selectionType = selectionNames(selectionTypeIdx);

        experimentList = experimentInfoMap(selectionType);
        experimentsClassificationMap = containers.Map();

        for experimentNumber = experimentList
            [numPeaksMap, classesMap, distanceMap, ExpDistancesRanges] = calculatePerformancePerSubpath(vesselName, selectionType, experimentNumber, numWaypoints, peak_analysis, resultsPath, reuseSavedResults);
            experimentsClassificationMap(string(experimentNumber)) = containers.Map({'numberOfPeaks' 'classes', 'distances'},{numPeaksMap, classesMap, distanceMap});

            for wptIndex = 2:numWaypoints    
                distancesIntervall(wptIndex-1,1) = min([ExpDistancesRanges(wptIndex-1,1); distancesIntervall(wptIndex-1,1)]);
                distancesIntervall(wptIndex-1,2) = max([ExpDistancesRanges(wptIndex-1,2); distancesIntervall(wptIndex-1,2)]);
            end
        end
        selectionTypeClassification(selectionType) = experimentsClassificationMap;    
    end

end

function [numPeaksMap, classesMap, distanceMap, distancesRanges] = calculatePerformancePerSubpath(vesselName, selectionType, experimentNumber, numInitialWaypoints, peak_analysis, resultsPath, reuseSavedResults)
    % Build per-waypoint classification results for one experiment.
    %
    % numPeaksMap: waypoint index -> per-individual peak counts.
    % classesMap: waypoint index -> "missing" / "unstable" / "stable".
    % distanceMap: waypoint index -> distance from the original waypoint.
    % distancesRanges: min/max distance range per waypoint in this experiment.
    vesselInformation = loadShipSearchParameters(vesselName);
    intialPointsMatrix = [zeros(1,vesselInformation.pointDimension); ...
                          reshape(vesselInformation.initialPoints,[vesselInformation.pointDimension, vesselInformation.numWaypoints])'];

    basepath = append(resultsPath, '/', vesselName,'/', selectionType, "-exNum", string(experimentNumber));
    approachInfo = analysisApproachInfo(selectionType);

    distancesRanges = [inf 0].*ones(numInitialWaypoints-1,1);

    numPeaksMap = containers.Map();
    classesMap = containers.Map();
    distanceMap = containers.Map();
    classesCountMatrix = [];
    filepath = append(resultsPath, '/', vesselName,'/', selectionType, "-exNum", string(experimentNumber), "/classificiation.mat");
    if reuseSavedResults && isfile(filepath)
        load(filepath,"numPeaksMap","classesMap", "classesCountMatrix","distanceMap", "distancesRanges");
    end
        % Classify each stored subpath from the saved replay/experiment files.
        for subpathIdx = 2:numInitialWaypoints
            if isKey(classesMap,string(subpathIdx))
                continue;
            end
            numPeaksMatrix = [];
            individualClassList = [];
            distancesFromInitialWaypointsList = [];

            vesselResultsPath = append(resultsPath, "/", vesselName,"/", selectionType, "-exNum", string(experimentNumber),"/WptIdx-");

            if approachInfo.isFullWP
                load(vesselResultsPath + "resultsWpt-" + string(subpathIdx), "finalPopulation","distancesWpt","subPathDistanceMatrixWpt","individualClassMatrixWpt","numPeaksMatrixWpt", "timestamps");
            elseif approachInfo.isKmeans
                load(vesselResultsPath + "resultsWpt-" + string(subpathIdx),"mappingOfIndexes", "paretoFrontPopulations", "indexesParetoFront", "prevObjectivesMap", "timestamp");
                finalPopulation = paretoFrontPopulations;
            else
                load(vesselResultsPath + "resultsWpt-" + string(subpathIdx), "finalPopulation", "indexOfBestIteration", "prevWptObjectiveScores", "timestamp");
            end
        
            decs = finalPopulation.decs;
            numberOfIndividuals = size(decs,1);
            if approachInfo.isFullWP
                % Full-path search already stores class and distance data in
                % the resultsWpt file, so no per-individual iter-file scan is needed.
                numPeaksMatrix = [numPeaksMatrix; numPeaksMatrixWpt'];
                individualClassList = [individualClassList; individualClassMatrixWpt];
                distancesFromInitialWaypointsList = [distancesFromInitialWaypointsList; distancesWpt];
        
            else
                intialPoint = intialPointsMatrix(subpathIdx,:);

                % Standard incremental approaches classify each individual from
                % its saved iter file by counting oscillation peaks in the angles.
                for individualIndex = 1:numberOfIndividuals
        
                    iterationPath = append(basepath, "/WptIdx-", string(subpathIdx),"-iter",string(individualIndex));
                    load(iterationPath, "angles", "reachedWaypoint");
                    
                    numAngles = size(angles,2);
                    individualNumAngles = [];
                    if reachedWaypoint == true
                        
                        for angIdx = 1:numAngles
                            individualNumAngles = [individualNumAngles; calculateNumberOfPeaks(angles(:,angIdx), true, peak_analysis)];
                        end
        
                        if all(individualNumAngles == 0)
                            individualClass = "stable";
                        else
                            individualClass = "unstable";
                        end
                    else 
                        individualNumAngles = -1*ones(numAngles,1);
                        individualClass = "missing";
        
                    end
                    numPeaksMatrix = [numPeaksMatrix; individualNumAngles'];
                    individualClassList = [individualClassList; individualClass];

                    distanceFromInitialWpt  = pdist2(intialPoint,decs(individualIndex,:),'euclidean');
                    distancesFromInitialWaypointsList = [distancesFromInitialWaypointsList; distanceFromInitialWpt];
                end
            end

            distancesRanges(subpathIdx-1,1)  = min([min(distancesFromInitialWaypointsList); distancesRanges(subpathIdx-1,1)]);
            distancesRanges(subpathIdx-1,2)  = max([max(distancesFromInitialWaypointsList); distancesRanges(subpathIdx-1,2)]);

            numPeaksMap(string(subpathIdx)) = numPeaksMatrix;
            classesMap(string(subpathIdx)) = individualClassList;
            distanceMap(string(subpathIdx)) = distancesFromInitialWaypointsList;
            classesCountList = [sum(individualClassList == "missing") sum(individualClassList == "unstable") sum(individualClassList == "stable")];
            classesCountMatrix = [classesCountMatrix; classesCountList];
            checkpointFile = [tempname(fileparts(char(filepath))), '.mat'];
            save(checkpointFile, "numPeaksMap","classesMap", "classesCountMatrix", "distanceMap", "distancesRanges");
            [saved, message] = movefile(checkpointFile, filepath, 'f');
            if ~saved
                error('Analysis:CheckpointWrite','%s',message);
            end
        end
end
