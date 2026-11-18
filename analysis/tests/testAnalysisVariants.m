function tests = testAnalysisVariants
    tests = functiontests(localfunctions);
end

function setupOnce(testCase)
    root = fileparts(fileparts(fileparts(mfilename('fullpath'))));
    testCase.TestData.originalPath = path;
    addpath(genpath(fullfile(root,'analysis')));
    addpath(genpath(fullfile(root,'scripts')));
    addpath(genpath(fullfile(root,'frameworks','evolutionaryPlatform')));
end

function teardownOnce(testCase)
    path(testCase.TestData.originalPath);
end

function testExplicitSelectionAndFamilies(testCase)
    for vessel = ["remus100","nspauv","mariner"]
        found = loadExperimentsStatus(vessel);
        verifyEqual(testCase,found('FullWP10'),1:5);
        verifyEqual(testCase,found('FullWP'),1:30);
        verifyEqual(testCase,found('FullWP100'),1:30);
        verifyFalse(testCase,isKey(found,'IncWP_K2Means'));
        verifyFalse(testCase,isKey(found,'IncWP_K5Means'));
        if vessel=="remus100"
            verifyEqual(testCase,found('FullWP50'),1:3);
        else
            verifyFalse(testCase,isKey(found,'FullWP50'));
        end
    end
    for name = ["Full10","Full50"]
        info = analysisApproachInfo(name);
        verifyTrue(testCase,info.isFullWP);
        verifyEqual(testCase,info.populationSize,str2double(extractAfter(name,"Full")));
    end
    info = analysisApproachInfo('FullWP50');
    verifyTrue(testCase,info.isFullWP); verifyEqual(testCase,info.populationSize,50);
    info = analysisApproachInfo('IncWP-K5Means'); verifyTrue(testCase,info.isKmeans); verifyEqual(testCase,info.branches,5);
    info = analysisApproachInfo('FullWP_NP100'); verifyTrue(testCase,info.isFullWP); verifyEqual(testCase,info.populationSize,100);
    for k = [2 3 5]
        info = analysisApproachInfo("IncWP_K"+string(k)+"Means");
        verifyTrue(testCase,info.isKmeans);
        verifyTrue(testCase,info.isIncremental);
        verifyEqual(testCase,info.branches,k);
    end
end

function testFullWPMissingFlagLayouts(testCase)
    expected = logical([0 0 1;0 1 1]);
    verifyEqual(testCase,analysisMissingFlags([0;0;1;0;1;1],2,3),expected);
    verifyEqual(testCase,analysisMissingFlags(double(expected),2,3),expected);
    verifyEqual(testCase,analysisMissingFlags(double(expected'),2,3),expected);
end

function testFullWPProximityMatchesIncrementalLoading(testCase)
    folder = tempname; mkdir(folder); cleanup = onCleanup(@() rmdir(folder,'s'));
    settings = struct('initialPoints',[10 0 20 0],'pointDimension',2,'numWaypoints',2);
    incFolder = fullfile(folder,'IncWP_Unst-exNum1'); mkdir(incFolder);
    fullFolder = fullfile(folder,'FullWP50-exNum1'); mkdir(fullFolder);

    % Both candidates have total proximity 2 + 4 = 6 over two segments.
    Population = SOLUTION([20 4],[-2 6],0);
    save(fullfile(incFolder,'WptIdx-3-population-g1.mat'),'Population');
    Population = SOLUTION([10 2 20 4],[-2 6],0);
    save(fullfile(fullFolder,'FullWP50-population-g1.mat'),'Population');
    subPathDistanceMatrix = [1;2]; pathMissingFlagsMatrix = [0;0];
    save(fullfile(fullFolder,'FullWP50-paths-g1.mat'), ...
        'subPathDistanceMatrix','pathMissingFlagsMatrix');
    keys = {3,'3'};
    expected = [3,6/50];
    for k = 1:numel(keys)
        inc = getPopulation(settings,folder,[],[],'IncWP_Unst',1,keys{k});
        full = getPopulation(settings,folder,[],[],'FullWP50',1,keys{k});
        incScores = inc.objs; fullScores = full.objs;
        verifyEqual(testCase,fullScores(:,2),expected(k),'AbsTol',1e-12);
        verifyEqual(testCase,fullScores,incScores,'AbsTol',1e-12);
    end

    % Check both prepared-file names. Keep their existing instability value:
    % this test changes only proximity, not the separate prefix-average issue.
    finalPopulation = SOLUTION([20 4],[-1.5 3],0);
    for suffix = [".mat","-population.mat"]
        filename = fullfile(fullFolder,"WptIdx-resultsWpt-3"+suffix);
        save(filename,'finalPopulation');
        for k = 1:numel(keys)
            full = getPopulation(settings,folder,[],[],'FullWP50',1,keys{k});
            scores = full.objs;
            verifyEqual(testCase,scores,[-1.5 expected(k)],'AbsTol',1e-12);
        end
        saved = load(filename,'finalPopulation');
        verifyEqual(testCase,saved.finalPopulation.objs,[-1.5 3]);
        delete(filename);
    end
end

function testCumulativeTimesAndBranchReset(testCase)
    folder = tempname; mkdir(folder); cleanup = onCleanup(@() rmdir(folder,'s'));
    raw = {[2;4],[2;4;6;8],[1;3],[1;3;5;7]};
    Population = struct('decs',zeros(2,3),'objs',zeros(2,2),'cons',zeros(2,1));
    for k = 1:4
        save(fullfile(folder,"WptIdx-3-population-g"+k+".mat"),'Population');
        timestamps = raw{k}; save(fullfile(folder,"WptIdx-3-paths-g"+k+".mat"),'timestamps');
    end
    mappingOfIndexes = [(1:8)',repelem((1:4)',2),[ones(4,1);2*ones(4,1)]];
    save(fullfile(folder,'WptIdx-resultsWpt-3.mat'),'mappingOfIndexes');
    actual = analysisWaypointTimestamps(folder,'IncWP-K2Means',3);
    verifyEqual(testCase,actual,[2;4;6;8;9;11;13;15]);
    delete(fullfile(folder,'WptIdx-3-population-g2.mat'));
    verifyError(testCase,@() analysisGenerationFiles(folder,3),'Analysis:MissingGeneration');
end

function testTimeLimitedMetricsKeepEveryApproach(testCase)
    folder = tempname; mkdir(folder); cleanup = onCleanup(@() rmdir(folder,'s'));
    [resultsPath,analysisPath,originalNames,waypointCount] = fixture(folder);
    report = addTimeLimitedFullWP('remus100',resultsPath,analysisPath,'perApproach');
    verifyEqual(testCase,height(report),6);
    verifyEqual(testCase,sort(report.RetainedIndividuals),[0;0;2;2;3;3]);
    base = fullfile(analysisPath,'remus100','AnalysedResults');
    saved = loadAnalysisResults(base,'candidates');
    verifyEqual(testCase,saved.experimentInfoMap.Count,numel(originalNames)+6);
    for name = originalNames, verifyTrue(testCase,isKey(saved.experimentInfoMap,name)); end
    unrestricted = saved.approachSortedInfoMap('FullWP50'); runs = unrestricted('2'); run = runs('1');
    verifyEqual(testCase,run('timestamp'),[2;4;8]);
    limited = saved.approachSortedInfoMap('FullWP50_timeLimited_IncWP_K3Means'); runs = limited('2'); run = runs('1');
    verifyEqual(testCase,run('timestamp'),[2;4]); % include completion exactly at cutoff
    calculateMetrics('remus100',resultsPath,analysisPath);
    final = loadAnalysisResults(base,'metrics','Variables','metrics');
    for waypoint = 2:waypointCount+1
        metrics = final.metrics(string(waypoint));
        verifyEqual(testCase,metrics.Count,saved.experimentInfoMap.Count+1);
        for name = string(saved.experimentInfoMap.keys())
            data = metrics(name);
            for key = ["HV","IGD","uniqueStats","clusterData","bracketsDistanceCount","bracketsTimeCount"]
                verifyTrue(testCase,isKey(data,key));
            end
        end
        empty = metrics('FullWP10_timeLimited_IncWP_K2Means');
        verifyEqual(testCase,empty('HV'),0); verifyTrue(testCase,isnan(empty('IGD')));
    end
    for waypoint = 2:waypointCount+1
        metrics = final.metrics(string(waypoint));
        for name = ["FullWP10","FullWP50"]
            if name=="FullWP10", count = 5; else, count = 3; end
            value = metrics(name);
            value('HV') = (1:count)'; value('IGD') = NaN(count,1);
            value('experimentNumbers') = (1:count)';
            timing = value('wayPointTimeInfo');
            timing('approachTimeExperiments') = 1:count;
            timing('AverageTime') = mean(1:count);
            value('wayPointTimeInfo') = timing;
            metrics(name) = value;
        end
        final.metrics(string(waypoint)) = metrics;
    end
    saveAnalysisResults(base,'metrics',struct('metrics',final.metrics,'experimentInfoMap',saved.experimentInfoMap));
    figuresBefore = findall(groot,'Type','figure');
    output = displayCalculatedMetricsRelevant('remus100',analysisPath);
    verifyEqual(testCase,numel(findall(groot,'Type','figure')),numel(figuresBefore));
    verifyEqual(testCase,numel(output.plotFiles),5*waypointCount);
    verifyTrue(testCase,all(isfile(fullfile(base,output.plotFiles))));
    randomRows = output.summary.Approach=="RandomSearch";
    verifyEqual(testCase,sum(randomRows),waypointCount);
    verifyEqual(testCase,output.summary.Experiments(output.summary.Approach=="FullWP50"),repmat(3,waypointCount,1));
    verifyEqual(testCase,output.summary.Experiments(output.summary.Approach=="FullWP10"),repmat(5,waypointCount,1));
    pair = output.pairwise.ApproachA=="FullWP10" & output.pairwise.ApproachB=="FullWP50";
    verifyEqual(testCase,output.pairwise.SamplesA(pair),repmat(5,waypointCount,1));
    verifyEqual(testCase,output.pairwise.SamplesB(pair),repmat(3,waypointCount,1));
    for waypoint = 2:waypointCount+1
        metrics = final.metrics(string(waypoint));
        verifyTrue(testCase,isKey(metrics,'StatisticalComparisonResults'));
    end
    verifyEqual(testCase,height(output.summary),waypointCount*saved.experimentInfoMap.Count);
    verifyEqual(testCase,height(output.pairwise),waypointCount*nchoosek(saved.experimentInfoMap.Count,2));
end

function testSharedCutoff(testCase)
    folder = tempname; mkdir(folder); cleanup = onCleanup(@() rmdir(folder,'s'));
    [resultsPath,analysisPath,names,~] = fixture(folder);
    report = addTimeLimitedFullWP('remus100',resultsPath,analysisPath); % default shared maximum
    verifyEqual(testCase,report.CutoffSeconds,[9;9]);
    verifyEqual(testCase,report.RetainedIndividuals,[3;3]);
    saved = loadAnalysisResults(fullfile(analysisPath,'remus100','AnalysedResults'),'candidates','Variables','experimentInfoMap');
    verifyEqual(testCase,saved.experimentInfoMap.Count,numel(names)+2);
end

function testAverageCutoff(testCase)
    folder = tempname; mkdir(folder); cleanup = onCleanup(@() rmdir(folder,'s'));
    [resultsPath,analysisPath,names,~] = fixture(folder);
    report = addTimeLimitedFullWP('remus100',resultsPath,analysisPath,'averageIncremental');
    verifyEqual(testCase,report.CutoffSeconds,repmat(14/3,2,1),'AbsTol',1e-12);
    verifyEqual(testCase,report.RetainedIndividuals,[2;2]);
    verifyTrue(testCase,all(startsWith(report.TimeSource,"mean(")));
    saved = loadAnalysisResults(fullfile(analysisPath,'remus100','AnalysedResults'),'candidates','Variables','experimentInfoMap');
    verifyEqual(testCase,saved.experimentInfoMap.Count,numel(names)+2);
    for name = names, verifyTrue(testCase,isKey(saved.experimentInfoMap,name)); end
end

function [resultsPath,analysisPath,names,waypointCount] = fixture(folder)
    resultsPath = fullfile(folder,'data'); analysisPath = fullfile(folder,'analysis');
    base = fullfile(analysisPath,'remus100','AnalysedResults'); mkdir(base);
    settings = loadShipSearchParameters('remus100'); waypointCount = settings.numWaypoints;
    names = ["FullWP10","FullWP50","IncWP_K2Means","IncWP_K3Means","IncWP_K5Means","RandomSearch"];
    experimentInfoMap = containers.Map(); approachSortedInfoMap = containers.Map();
    selectionTypeClassification = containers.Map(); selectionTypeTimeStamps = containers.Map();
    for name = names
        experimentInfoMap(name) = 1;
        waypoints = containers.Map(); numPeaks = containers.Map(); labels = containers.Map(); distances = containers.Map(); times = containers.Map();
        for waypoint = 2:waypointCount+1
            timestamp = [2;4;8]; classes = ["stable";"unstable";"missing"];
            run = containers.Map({'classes','decisions','objectives,','constraints','timestamp'}, ...
                {classes,[0 0 0;1 1 1;2 2 2],[-1 0;-2 1;-999999999 2],zeros(3,1),timestamp});
            waypoints(string(waypoint)) = containers.Map({'1'},{run});
            numPeaks(string(waypoint)) = zeros(3,3); labels(string(waypoint)) = classes;
            distances(string(waypoint)) = [0;1;2]; times(string(waypoint)) = timestamp;
        end
        approachSortedInfoMap(name) = waypoints;
        classification = containers.Map({'numberOfPeaks','classes','distances'},{numPeaks,labels,distances});
        selectionTypeClassification(name) = containers.Map({'1'},{classification});
        if startsWith(name,'FullWP'), selectionTypeTimeStamps(name) = containers.Map({'1'},{[2;4;8]});
        else, selectionTypeTimeStamps(name) = containers.Map({'1'},{times}); end
        info = analysisApproachInfo(name);
        if info.isIncremental
            destination = fullfile(resultsPath,'remus100',name+'-exNum1'); mkdir(destination);
            budgetMap = containers.Map({'IncWP_K2Means','IncWP_K3Means','IncWP_K5Means'},{1,4,9});
            fullSearchTime = budgetMap(name); save(fullfile(destination,'finalInformation.mat'),'fullSearchTime');
        end
    end
    saveAnalysisResults(base,'classification',struct('selectionTypeClassification',selectionTypeClassification, ...
        'experimentInfoMap',experimentInfoMap));
    saveAnalysisResults(base,'timing',struct('selectionTypeTimeStamps',selectionTypeTimeStamps, ...
        'experimentInfoMap',experimentInfoMap));
    saveAnalysisResults(base,'candidates',struct('approachSortedInfoMap',approachSortedInfoMap, ...
        'experimentInfoMap',experimentInfoMap));
end
