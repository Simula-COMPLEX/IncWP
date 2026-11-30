function exportAnalysisData(vesselName,resultsPath,exportPath)
    experimentInfoMap = loadExperimentsStatus(vesselName);
    settings = loadShipSearchParameters(vesselName);
    referenceWaypoints = reshape(settings.initialPoints, ...
        [settings.pointDimension,settings.numWaypoints])';

    for approach = string(experimentInfoMap.keys())
        if endsWith(approach,"_TimeCutoff")
            continue
        end

        approachInfo = analysisApproachInfo(approach);

        for experimentNumber = experimentInfoMap(approach)
            filename = fullfile(exportPath,vesselName,approach, ...
                "experiment-"+string(experimentNumber)+".h5");

            if isfile(filename)
                delete(filename)
            end

            folder = fileparts(filename);
            if ~isfolder(folder)
                mkdir(folder)
            end

            fileID = H5F.create(char(filename));
            H5F.close(fileID);

            h5writeatt(filename,"/","pointDimension",settings.pointDimension);
            h5writeatt(filename,"/","numWaypoints",settings.numWaypoints);
            writeArray(filename,"/referenceWaypoints",referenceWaypoints);

            finalInformation = fullfile(resultsPath,vesselName, ...
                approach+"-exNum"+string(experimentNumber), ...
                "finalInformation.mat");
            if isfile(finalInformation)
                savedTime = load(finalInformation,"fullSearchTime");
                if isfield(savedTime,"fullSearchTime")
                    h5writeatt(filename,"/","fullSearchTime", ...
                        savedTime.fullSearchTime);
                end
            end

            if approachInfo.isFullWP
                exportFullpathRaw(filename,resultsPath,vesselName, ...
                    approach,experimentNumber);
                continue
            end

            for waypoint = 2:settings.numWaypoints+1
                population = getPopulation( ...
                    settings, ...
                    fullfile(resultsPath,vesselName), ...
                    [],[],approach,experimentNumber,waypoint);

                group = "/waypoints/"+string(waypoint);
                writeArray(filename,group+"/decisions",population.decs);
                writeArray(filename,group+"/objectives",population.objs);
                writeArray(filename,group+"/constraints",population.cons);
                writeArray(filename,group+"/referenceWaypoint", ...
                    referenceWaypoints(waypoint-1,:));

                timestamps = loadTimestamps(resultsPath,vesselName,approach, ...
                    experimentNumber,waypoint,settings.numWaypoints+1,approachInfo);
                writeArray(filename,group+"/timestamps",timestamps);

                exportAngles(filename,group,resultsPath,vesselName, ...
                    approach,experimentNumber,waypoint,size(population.decs,1));
            end
        end
    end
end


function exportFullpathRaw(filename,resultsPath,vesselName,approach, ...
        experimentNumber)
    folder = fullfile(resultsPath,vesselName, ...
        approach+"-exNum"+string(experimentNumber));
    generationFiles = analysisGenerationFiles(folder);
    h5writeatt(filename,"/","numGenerations",numel(generationFiles));

    for generation = 1:numel(generationFiles)
        populationFile = fullfile(folder,generationFiles(generation).name);
        pathFile = strrep(populationFile,"-population-","-paths-");
        population = load(populationFile,"Population");
        pathData = load(pathFile,"paths","subPathDistanceMatrix","timestamps");
        group = "/fullpath/generations/"+string(generation);

        writeArray(filename,group+"/decisions",population.Population.decs);
        writeArray(filename,group+"/objectives",population.Population.objs);
        writeArray(filename,group+"/constraints",population.Population.cons);
        writeArray(filename,group+"/subPathDistances", ...
            pathData.subPathDistanceMatrix);
        writeArray(filename,group+"/timestamps",pathData.timestamps);

        numberOfIndividuals = size(population.Population.decs,1);
        angles = cell(numberOfIndividuals,1);
        transitions = cell(numberOfIndividuals,1);
        angleOffsets = zeros(numberOfIndividuals+1,1);
        transitionOffsets = zeros(numberOfIndividuals+1,1);

        for individual = 1:numberOfIndividuals
            path = pathData.paths(string(individual));
            angles{individual} = path("angles");
            transitions{individual} = path("transitionIndices");
            transitions{individual} = transitions{individual}(:);
            angleOffsets(individual+1) = angleOffsets(individual)+ ...
                size(angles{individual},1);
            transitionOffsets(individual+1) = transitionOffsets(individual)+ ...
                numel(transitions{individual});
        end

        writeArray(filename,group+"/angles",vertcat(angles{:}));
        writeArray(filename,group+"/angleOffsets",angleOffsets);
        writeArray(filename,group+"/transitionIndices", ...
            vertcat(transitions{:}));
        writeArray(filename,group+"/transitionOffsets",transitionOffsets);
    end
end


function timestamps = loadTimestamps(resultsPath,vesselName,approach, ...
        experimentNumber,waypoint,numInitialWaypoints,approachInfo)
    base = fullfile(resultsPath,vesselName, ...
        approach+"-exNum"+string(experimentNumber));

    if approachInfo.isFullWP
        saved = load(fullfile(base,"WptIdx-resultsWpt-"+ ...
            string(numInitialWaypoints)+".mat"),"timestamps");
        timestamps = saved.timestamps;
        return
    end

    if approach == "RandomSearch"
        generation = 1;
    elseif approachInfo.isKmeans
        if waypoint == 2
            searches = 1;
        else
            searches = approachInfo.branches;
        end

        timestamps = [];
        lastTimestamp = 0;

        for search = 1:searches
            budget = ceil((10*1000/((numInitialWaypoints-2)* ...
                approachInfo.branches+1))/10)*10;
            generation = ceil(budget*search/10);
            saved = load(fullfile(base,"WptIdx-"+string(waypoint)+ ...
                "-paths-g"+string(generation)+".mat"),"timestamps");
            adjusted = saved.timestamps+lastTimestamp;
            timestamps = [timestamps; adjusted];
            lastTimestamp = timestamps(end);
        end
        return
    else
        maximumEvaluations = round((10*1000/(numInitialWaypoints-1))/10)*10;
        generation = ceil(maximumEvaluations/10);
    end

    saved = load(fullfile(base,"WptIdx-"+string(waypoint)+ ...
        "-paths-g"+string(generation)+".mat"),"timestamps");
    timestamps = saved.timestamps;
end


function exportAngles(filename,group,resultsPath,vesselName,approach, ...
        experimentNumber,waypoint,numberOfIndividuals)
    angles = cell(numberOfIndividuals,1);
    reachedWaypoint = false(numberOfIndividuals,1);
    angleOffsets = zeros(numberOfIndividuals+1,1);

    base = fullfile(resultsPath,vesselName, ...
        approach+"-exNum"+string(experimentNumber));

    for individual = 1:numberOfIndividuals
        source = fullfile(base,"WptIdx-"+string(waypoint)+ ...
            "-iter"+string(individual)+".mat");
        saved = load(source,"angles","reachedWaypoint");
        angles{individual} = saved.angles;
        reachedWaypoint(individual) = saved.reachedWaypoint;
        angleOffsets(individual+1) = angleOffsets(individual)+size(saved.angles,1);
    end

    writeArray(filename,group+"/reachedWaypoint",uint8(reachedWaypoint));
    writeArray(filename,group+"/angleOffsets",angleOffsets);
    writeArray(filename,group+"/angles",vertcat(angles{:}));
end


function writeArray(filename,dataset,values)
    values = full(values);
    dimensions = size(values);

    if isempty(values)
        dimensions = [0 0];
    end

    h5create(filename,dataset,dimensions,"Datatype",class(values));
    h5write(filename,dataset,values);
end


function writeStrings(filename,dataset,values)
    writeArray(filename,dataset,uint8(char(string(values))));
end
