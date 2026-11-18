function population = getPopulation(vesselInformation, vesselResultsPathBase, populationSize, numGenerations, selectionName, experimentNumber, wptIndex)
% Read every saved candidate, independent of population size or branch count.
% populationSize/numGenerations remain accepted for existing callers.
    waypoint = str2double(string(wptIndex));
    folder = fullfile(vesselResultsPathBase,string(selectionName)+"-exNum"+string(experimentNumber));
    info = analysisApproachInfo(selectionName);
    if info.isFullWP
        archived = fullfile(folder,"WptIdx-resultsWpt-"+string(waypoint)+"-population.mat");
        if isfile(archived)
            saved = load(archived,'finalPopulation');
            population = rescaleFullWPProximity(saved.finalPopulation,waypoint,wptIndex);
            return;
        end
        archived = fullfile(folder,"WptIdx-resultsWpt-"+string(waypoint)+".mat");
        if isfile(archived)
            saved = load(archived,'finalPopulation');
            if isfield(saved,'finalPopulation')
                population = rescaleFullWPProximity(saved.finalPopulation,waypoint,wptIndex);
                return;
            end
        end
        files = analysisGenerationFiles(folder);
    else
        files = analysisGenerationFiles(folder,waypoint);
    end
    assert(~isempty(files),'Analysis:MissingPopulation','No population data in %s for waypoint %d.',folder,waypoint);
    objs = []; decs = []; cons = [];
    for k = 1:numel(files)
        if info.isFullWP
            saved = load(fullfile(folder,files(k).name),'Population');
        else
            saved = load(fullfile(folder,files(k).name),'Population','objectivesWithoutPrevList');
        end
        decisions = saved.Population.decs;
        scores = saved.Population.objs;
        if info.isFullWP
            pathFile = fullfile(folder,strrep(files(k).name,'-population-','-paths-'));
            data = load(pathFile,'subPathDistanceMatrix','pathMissingFlagsMatrix');
            prefix = waypoint-1;
            nominal = reshape(vesselInformation.initialPoints,vesselInformation.pointDimension,[])';
            proximity = zeros(size(decisions,1),1);
            for j = 1:prefix
                columns = (j-1)*vesselInformation.pointDimension+(1:vesselInformation.pointDimension);
                proximity = proximity + sqrt(sum((decisions(:,columns)-nominal(j,:)).^2,2));
            end
            % Match incremental scaling, including historical character keys in HV.
            scores = [-data.subPathDistanceMatrix(prefix,:)', proximity/(wptIndex-1)];
            flags = analysisMissingFlags(data.pathMissingFlagsMatrix,size(decisions,1),vesselInformation.numWaypoints);
            missing = any(flags(:,1:prefix),2);
            scores(missing,1) = -999999999;
            columns = (prefix-1)*vesselInformation.pointDimension+(1:vesselInformation.pointDimension);
            decisions = decisions(:,columns);
        else
            if isfield(saved,'objectivesWithoutPrevList')
                [missing,~] = getIndexesOfMissingPaths(saved.objectivesWithoutPrevList);
                scores(missing,1) = -999999999;
            end
            % Preserve the historical divisor arithmetic on the supplied key.
            scores(:,2) = scores(:,2)/(wptIndex-1);
        end
        decs = [decs; decisions];
        objs = [objs; scores];
        cons = [cons; saved.Population.cons];
    end
    population = SOLUTION(decs,objs,cons);
end

function population = rescaleFullWPProximity(savedPopulation,waypoint,wptIndex)
% Prepared FullWP files store mean proximity. Recover the sum before applying
% the same divisor as incremental loading; leave saved files and instability unchanged.
    scores = savedPopulation.objs;
    scores(:,2) = scores(:,2)*(waypoint-1)/(wptIndex-1);
    population = SOLUTION(savedPopulation.decs,scores,savedPopulation.cons);
end
