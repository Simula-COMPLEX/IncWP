function tests = testComparisonFitness
    tests = functiontests(localfunctions);
end

function setupOnce(testCase)
    root = fileparts(fileparts(fileparts(mfilename('fullpath'))));
    testCase.TestData.oldPath = path;
    addpath(fullfile(root,'validation'));
    addpath(fullfile(root,'scripts','vesselSearch','globalSearch'));
    addpath(fullfile(root,'scripts','vesselSearch','incrementalSearch'));
    addpath(fullfile(root,'scripts','vesselSearch','helpers'));
    addpath(fullfile(root,'scripts','approaches','IncWP'));
    addpath(fullfile(root,'frameworks','evolutionaryPlatform', ...
        'BIMK-PlatEMO-4.7.0.0','PlatEMO','Problems'));
end

function teardownOnce(testCase)
    path(testCase.TestData.oldPath);
end

function testIdenticalStraightRoutes(testCase)
    waypoints = [0 0;2 0;4 0];
    segments = {[0 0;1 0;2 0];[2 0;3 0;4 0]};
    path = vertcat(segments{:});
    [fitness,steps] = calculateComparisonFitness([2 0 4 0],waypoints,0.1, ...
        path,path,segments,segments,[1;1],[1;1],"");
    verifyEqual(testCase,steps.FullInstabilityFitness,[-1;-1]);
    verifyEqual(testCase,fitness.FullInstabilityFitness,[-1;-1]);
    verifyEqual(testCase,fitness.FullProximityFitness,[0;0]);
    verifyEqual(testCase,fitness.FitnessMatch,[1;1]);
end

function testLongerIncrementalPath(testCase)
    waypoints = [0 0;2 0;4 0];
    full = {[0 0;1 0;2 0];[2 0;3 0;4 0]};
    inc = {[0 0;1 1;2 0];[2 0;3 0;4 0]};
    [fitness,steps] = calculateComparisonFitness([2 0 4 0],waypoints,0.1, ...
        vertcat(full{:}),vertcat(inc{:}),full,inc,[1;1],[1;1],"");
    verifyEqual(testCase,steps.IncInstabilityFitness,[-sqrt(2);-1],'AbsTol',1e-12);
    verifyEqual(testCase,fitness.IncInstabilityFitness(1),-(sqrt(2)+1)/2,'AbsTol',1e-12);
    verifyEqual(testCase,fitness.FitnessMatch,[0;0]);
end

function testSelectedWaypointDenominator2D(testCase)
    checkSelectedWaypointDenominator(testCase, ...
        [100 0;200 0], [0 0;100 10;200 20], [0 0;95 5;205 15]);
end

function testSelectedWaypointDenominator3D(testCase)
    checkSelectedWaypointDenominator(testCase, ...
        [100 0 10;200 0 20], [0 0 0;100 10 15;200 20 25], ...
        [0 0 0;95 5 12;205 15 23]);
end

function checkSelectedWaypointDenominator(testCase, nominal, selected, travelled)
    % The recorded transition differs from the selected waypoint, and each
    % nominal target differs from the selected endpoint. Both distinctions matter.
    segments = {travelled(1:2,:); travelled(2:3,:)};
    initialPoints = reshape(nominal',1,[]);
    decisions = reshape(selected(2:end,:)',1,[]);
    segmentRatios = [norm(travelled(2,:)-travelled(1,:))/norm(nominal(1,:)-selected(1,:)); ...
        norm(travelled(3,:)-travelled(2,:))/norm(nominal(2,:)-selected(2,:))];
    [~, fullMean, prefixMeans, missing] = evalauteWaypointsAndPath( ...
        initialPoints, [], decisions, travelled, segments, [2;3], 2);
    verifyEqual(testCase, fullMean, mean(segmentRatios), 'AbsTol',1e-12);
    verifyEqual(testCase, prefixMeans, cumsum(segmentRatios)./[1;2], 'AbsTol',1e-12);
    verifyEqual(testCase, missing, [0;0]);

    [fitness, steps] = calculateComparisonFitness(initialPoints,selected,30, ...
        travelled,travelled,segments,segments,[1;1],[1;1],"");
    verifyEqual(testCase, steps.IncInstabilityFitness, -segmentRatios, 'AbsTol',1e-12);
    verifyEqual(testCase, fitness.IncInstabilityFitness(1), -fullMean, 'AbsTol',1e-12);
    verifyEqual(testCase, fitness.FullInstabilityFitness(1), -fullMean, 'AbsTol',1e-12);
end

function testKmeansStartsWithoutAnExtraSegment(testCase)
    % Exercise the actual runner, stopping at its first search call. The stub
    % prevents optimization, vessel simulation, and experiment output writes.
    folder = tempname; mkdir(folder);
    oldPath = path; oldRng = rng;
    cleanup = onCleanup(@() restoreTestEnvironment(folder,oldPath,oldRng));
    writeTestStub(folder,'platemo',[
        "function platemo(varargin)"
        "idx = find(strcmp(varargin(1:2:end),'parameter'),1);"
        "parameters = varargin{2*idx};"
        "save(fullfile(fileparts(mfilename('fullpath')),'captured.mat'),'parameters');"
        "error('ComparisonTest:StoppedBeforeSearch','Stopped before search.');"
        "end"]);
    addpath(folder,'-begin');
    clear platemo
    for clusters = [2 3 5]
        verifyError(testCase,@() runIncWPKmeans("mariner",string(folder),1,1,2,clusters), ...
            'ComparisonTest:StoppedBeforeSearch');
        captured = load(fullfile(folder,'captured.mat'),'parameters');
        verifySize(testCase,captured.parameters.prevWptObjectiveScores,[0 2]);
    end
end

function testKmeansSegmentAverageMatchesIncrementalFitness(testCase)
    % Use the real shared CalObj implementation with a fixed simulated path.
    folder = tempname; mkdir(folder);
    oldPath = path; oldRng = rng;
    cleanup = onCleanup(@() restoreTestEnvironment(folder,oldPath,oldRng));
    writeTestStub(folder,'runVesselSimulation',[
        "function [iteration,reached,len,last,subpath,angles] = runVesselSimulation(~,~)"
        "subpath = [0 0;1 1;2 0];"
        "iteration = 3; reached = true; len = 2*sqrt(2);"
        "last = subpath(end,:); angles = zeros(3,1);"
        "end"]);
    addpath(folder,'-begin');
    clear runVesselSimulation
    problem = incrementalWaypointProblem('N',1);
    problem.pointDimension = 2;
    problem.startWpt = [0 0]; problem.endWpt = [2 0];
    problem.iterationIndex = 0; problem.timestampList = [];
    problem.initialTimestamp = tic;
    problem.prevWptObjectiveScores = zeros(0,2);
    first = problem.CalObj([2 0]);
    verifyEqual(testCase,first,[-sqrt(2),0],'AbsTol',1e-12);

    % Two previous segment scores plus the current segment: divide by three.
    problem.prevWptObjectiveScores = [-1 2;-3 4];
    aggregate = problem.CalObj([2 0]);
    verifyEqual(testCase,aggregate,[-(4+sqrt(2))/3,6],'AbsTol',1e-12);
end

function testFullWPCompletedRoute2D(testCase)
    % Check FullWP's search helpers directly, without incremental simulation
    % or conversion into per-waypoint analysis populations.
    nominal = [4 0;8 0;12 0];
    selected = [4 1;8 2;12 3];
    recordedPath = [0 0;4 0;8 1;12 2];
    [transitions,segments,reached] = splitDataBetweenWaypoints(selected,1.1,recordedPath);
    verifyEqual(testCase,reached,3);
    verifyEqual(testCase,transitions,[2;3;4]);
    [proximity,instability,prefixMeans,missing] = evalauteWaypointsAndPath( ...
        reshape(nominal',1,[]),[],reshape(selected',1,[]), ...
        recordedPath,segments,transitions,reached);
    % Lengths: 4, sqrt(17), sqrt(17).
    % Previous selected waypoint -> nominal target distances: 4, sqrt(17), sqrt(20).
    expectedMean = (2+sqrt(17)/sqrt(20))/3;
    verifyEqual(testCase,instability,expectedMean,'AbsTol',1e-12);
    verifyEqual(testCase,prefixMeans,[1;1;expectedMean],'AbsTol',1e-12);
    verifyEqual(testCase,proximity,6,'AbsTol',1e-12); % Offsets 1 + 2 + 3.
    verifyEqual(testCase,missing,zeros(3,1));
end

function testFullWPCompletedRoute3D(testCase)
    nominal = [4 0 1;8 0 2;12 0 3];
    selected = [4 1 1;8 2 2;12 3 3];
    recordedPath = [0 0 0;selected];
    [transitions,segments,reached] = splitDataBetweenWaypoints(selected,0.1,recordedPath);
    verifyEqual(testCase,reached,3);
    [proximity,instability,prefixMeans,missing] = evalauteWaypointsAndPath( ...
        reshape(nominal',1,[]),[],reshape(selected',1,[]), ...
        recordedPath,segments,transitions,reached);
    % Every segment has length sqrt(18); denominator squared: 17, 18, 21.
    firstRatio = sqrt(18)/sqrt(17);
    expectedMean = (firstRatio+1+sqrt(18)/sqrt(21))/3;
    verifyEqual(testCase,instability,expectedMean,'AbsTol',1e-12);
    verifyEqual(testCase,prefixMeans,[firstRatio;(firstRatio+1)/2;expectedMean],'AbsTol',1e-12);
    verifyEqual(testCase,proximity,6,'AbsTol',1e-12);
    verifyEqual(testCase,missing,zeros(3,1));
end

function testFullWPUnreachedFinalWaypointMustBeMarkedMissing(testCase)
    % Diagnostic regression: expected to FAIL until FullWP arrival handling
    % is separately approved and fixed. No vessel simulator is called here.
    targets = [10 0;20 0;30 0];
    recordedPath = [0 0;10 0;20 0;25 0]; % Final target was never reached.
    [transitions,segments,reached] = splitDataBetweenWaypoints(targets,0.1,recordedPath);
    verifyEqual(testCase,reached,2);
    decisions = reshape(targets',1,[]);
    [~,~,~,missing] = evalauteWaypointsAndPath( ...
        decisions,[],decisions,recordedPath,segments,transitions,reached);
    verifyEqual(testCase,missing,[0;0;1], ...
        'The unfinished third segment must be marked missing, despite having a transition entry.');
end

function writeTestStub(folder,name,lines)
    fid = fopen(fullfile(folder,[name '.m']),'w');
    assert(fid~=-1,'ComparisonTest:StubFile','Cannot create temporary test stub.');
    cleanup = onCleanup(@() fclose(fid));
    fprintf(fid,'%s\n',char(strjoin(lines,newline)));
end

function restoreTestEnvironment(folder,oldPath,oldRng)
    path(oldPath);
    clear platemo runVesselSimulation
    rng(oldRng);
    rmdir(folder,'s');
end

function testFailureAndUnavailableSegments(testCase)
    waypoints = [0 0;2 0;4 0];
    segments = {[0 0;1 0];[]};
    path = segments{1};
    [fitness,steps] = calculateComparisonFitness([2 0 4 0],waypoints,0.1, ...
        path,path,segments,segments,[0;NaN],[0;NaN],"");
    verifyEqual(testCase,steps.FullInstabilityFitness(1),-999999999);
    verifyTrue(testCase,isnan(steps.FullInstabilityFitness(2)));
    verifyFalse(testCase,fitness.Comparable(1));
    verifyTrue(testCase,isnan(fitness.FitnessMatch(1)));
end
