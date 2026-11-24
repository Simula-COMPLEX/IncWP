function report = diagnoseHVDataLoading(vesselName, projectRoot, extraRoots)
% Read-only audit: does not run analysis, create plots, or write any files.
% From the project root:
%   addpath('analysis');
%   report = diagnoseHVDataLoading("remus100");
% Run separately for "nspauv" and "mariner", on both local and server copies.
% Optional arguments: project root, then additional raw/analysis root folders.
% Snapshot names identify locations, NOT which published figure they produced.
% Raw files are inventoried, not loaded or compared for numerical equality.
% Approach groups legacy/new names; StoredApproach preserves the actual MAT key.

    if nargin < 1, vesselName = "remus100"; end
    if nargin < 2 || isempty(projectRoot)
        projectRoot = fileparts(fileparts(mfilename('fullpath')));
    end
    if nargin < 3, extraRoots = strings(0,1); end
    vesselName = string(validatestring(vesselName, {'remus100','nspauv','mariner'}));
    fprintf('\nHV DATA AUDIT: %s\nProject: %s\nWorking directory: %s\n', ...
        vesselName, projectRoot, pwd);
    fprintf('Read-only: no analysis functions are executed; no files are written.\n');

    % Read source text rather than executing possibly modified server scripts.
    sources = { ...
        'analysis/runAnalysis.m', 'dataPath|analysisPath|reuseSavedResults|combinedFile'; ...
        'analysis/loadExperimentsStatus.m', '.*'; ...
        'analysis/displayFunctions/displayCalculatedMetricsRelevant.m', 'baseResultsPath =|loadExperimentsStatus|filelocation =|load\(filelocation'; ...
        'analysis/metric/calculateMetrics.m', 'inputFile =|inputStamp =|saved.inputStamp'; ...
        'loadExperimentsStatusOriginal.m', '.*'; ...
        'analysis/resultFiles/analysisVesselFolder.m', '.*'; ...
        'migrateExperimentFolders.m', 'MaxInstability|Unst|newNumbers|gaps|sourceRoot|targetRoot'; ...
        'replication/migrateExperimentFolders.m', 'MaxInstability|Unst|newNumbers|gaps|sourceRoot|targetRoot'};
    for i = 1:size(sources,1)
        path = fullfile(projectRoot, sources{i,1});
        [~, name] = fileparts(path);
        matches = string(which(name, '-all'));
        matches(matches == "") = [];
        fprintf('\nFunction lookup: %s\n', name);
        if isempty(matches), fprintf('  Not on the current MATLAB path.\n'); end
        for j = 1:numel(matches), fprintf('  %s\n', matches(j)); end
        printSource(path, sources{i,2});
        if ~isempty(matches) && isfile(matches(1)) && ~strcmp(matches(1), path)
            fprintf('  ALSO showing the file MATLAB would actually call:\n');
            printSource(matches(1), sources{i,2});
        end
    end
    for name = ["getPopulation", "calculateMetrics", "hypervolume", "displayCalculatedMetricsRelevant"]
        fprintf('\nFunction lookup: %s\n', name);
        disp(which(char(name), '-all'));
    end

    % Discover actual spelling/case, including the legacy AnalyseResults root.
    entries = dir(projectRoot);
    rootNames = ["experimentsData","ExperimentsResults","analysisResults","AnalyseResults"];
    roots = string(extraRoots);
    roots = roots(:);
    for i = 1:numel(entries)
        if entries(i).isdir && any(strcmpi(entries(i).name, rootNames))
            roots(end+1,1) = string(fullfile(projectRoot, entries(i).name));
        end
    end
    initialRoots = roots;
    for i = 1:numel(initialRoots)
        nested = fullfile(initialRoots(i), 'experimentsData');
        if isfolder(nested), roots(end+1,1) = nested; end
    end
    roots = unique(roots, 'stable');
    report = table('Size',[0,10], ...
        'VariableTypes',{'string','string','string','double','double','double','double','double','string','string'}, ...
        'VariableNames',{'Snapshot','Waypoint','Approach','Count','FiniteCount','MedianHV','MinHV','MaxHV','ExperimentNumbers','StoredApproach'});
    for r = 1:numel(roots)
        root = roots(r);
        fprintf('\nROOT: %s\n', root);
        migrationReports(root, vesselName);
        vessels = dir(root);
        for v = 1:numel(vessels)
            aliases = vesselName;
            if vesselName == "remus100", aliases(end+1) = "remus"; end
            if ~vessels(v).isdir || ~any(strcmpi(vessels(v).name, aliases)), continue; end
            vesselFolder = string(fullfile(root, vessels(v).name));
            fprintf('\nVESSEL FOLDER (actual spelling): %s\n', vesselFolder);
            rawInventory(vesselFolder);
            folders = vesselFolder;
            children = dir(vesselFolder);
            for c = 1:numel(children)
                if children(c).isdir && strcmpi(children(c).name, 'AnalysedResults')
                    folders(end+1) = string(fullfile(vesselFolder, children(c).name));
                end
            end
            if numel(folders) > 1
                fprintf('Nested AnalysedResults folder exists; this alone does not mean duplicate results exist.\n');
            end
            for f = 1:numel(folders)
                try
                    report = snapshotReport(folders(f), report);
                catch err
                    fprintf('Could not fully inspect %s: %s\n', folders(f), err.message);
                end
            end
        end
    end
    fprintf('\nSAVED HV COMPARISON (read by approach key, independent of plot order)\n');
    fprintf('Approach uses the current name; StoredApproach is the exact key read from each MAT file.\n');
    disp(report);
    fprintf(['No HV was recalculated. Missing provenance is reported as unknown.\n' ...
        'Matching run numbers do not establish matching runs after renumbering.\n' ...
        'File counts, dates and sizes do not prove identical raw data.\n' ...
        'A snapshot is not proven to be the source of an old figure.\n']);
end

function printSource(path, pattern)
    fprintf('Source: %s\n', path);
    if ~isfile(path), fprintf('  File absent.\n'); return; end
    lines = splitlines(string(fileread(path)));
    for i = 1:numel(lines)
        if ~isempty(regexp(char(lines(i)), pattern, 'once')) && strlength(strtrim(lines(i))) > 0
            fprintf('  %4d: %s\n', i, lines(i));
        end
    end
end

function migrationReports(root, vesselName)
    files = dir(fullfile(root, 'folder-migration-*.csv'));
    for i = 1:numel(files)
        path = fullfile(files(i).folder, files(i).name);
        fprintf('Migration record: %s\n', path);
        try
            t = readtable(path, 'TextType','string');
            if all(ismember({'Vessel','Approach'}, t.Properties.VariableNames))
                disp(t(strcmpi(t.Vessel,vesselName) & contains(t.Approach,'Unst'),:));
            else
                fprintf('  Unrecognised columns; inspect this record manually.\n');
            end
        catch err
            fprintf('  Could not read record: %s\n', err.message);
        end
    end
end

function rawInventory(folder)
    runs = dir(folder);
    runCount = 0;
    renamedNumbers = [];
    for i = 1:numel(runs)
        if ~runs(i).isdir || isempty(regexpi(runs(i).name, ...
                '^(deprecated-)?(IncWP_Unst|MaxInstabilitySel)-exNum\d+$', 'once'))
            continue;
        end
        runCount = runCount + 1;
        renamed = regexp(runs(i).name, '^IncWP_Unst-exNum(\d+)$', 'tokens','once');
        if ~isempty(renamed), renamedNumbers(end+1) = str2double(renamed{1}); end
        path = fullfile(folder, runs(i).name);
        files = dir(fullfile(path, 'WptIdx-*-population-g*.mat'));
        fprintf('  RAW %s: %d generation files', runs(i).name, numel(files));
        if isempty(files), fprintf(' (none found)\n'); continue; end
        fprintf('; newest %s\n', datestr(max([files.datenum]),31));
        pairs = zeros(0,2);
        for j = 1:numel(files)
            token = regexp(files(j).name, '^WptIdx-(\d+)-population-g(\d+)\.mat$', 'tokens','once');
            if ~isempty(token), pairs(end+1,:) = [str2double(token{1}),str2double(token{2})]; end
        end
        for w = reshape(unique(pairs(:,1)),1,[])
            g = sort(pairs(pairs(:,1)==w,2));
            fprintf('    wp%d: count=%d, generation=%d..%d, gaps=%d, duplicates=%d\n', ...
                w,numel(g),min(g),max(g),numel(setdiff(1:max(g),g)),numel(g)-numel(unique(g)));
        end
    end
    fprintf('  Unst raw folders found: %d (including old names/deprecated folders).\n',runCount);
    fprintf('  Exact IncWP_Unst folder numbers: %s\n',mat2str(sort(renamedNumbers)));
    fprintf('  Missing from 1:30: %s (compare with the configured selection above).\n', ...
        mat2str(setdiff(1:30,renamedNumbers)));
end

function report = snapshotReport(folder, report)
    combinedPath = fullfile(folder, 'combinedResults.mat');
    finalPath = fullfile(folder, 'finalResults.mat');
    if ~isfile(combinedPath) && ~isfile(finalPath), return; end
    fprintf('\nSNAPSHOT: %s\n', folder);
    fprintf('Location label only: neither its date nor its names prove which figure it produced.\n');
    combined = loadSelected(combinedPath, {'experimentInfoMap','waypointRangesMap'});
    final = loadSelected(finalPath, {'metrics','inputStamp','metricsComplete'});
    if isfield(combined,'experimentInfoMap') && isa(combined.experimentInfoMap,'containers.Map')
        selection = combined.experimentInfoMap;
        fprintf('Saved combinedResults experiment selection:\n');
        for key = reshape(keys(selection),1,[])
            fprintf('  %s: %s\n',key{1},mat2str(selection(key{1})));
        end
    end
    if isfield(final,'inputStamp') && isfile(combinedPath)
        info = dir(combinedPath);
        fprintf('Cache inputStamp [file modification datenum, file bytes] stored in finalResults: %s\n', ...
            mat2str(final.inputStamp,17));
        fprintf('Current combinedResults file metadata: %s\n',mat2str([info.datenum,info.bytes],17));
        fprintf('These are filesystem metadata, NOT experiment timestamp/time measurements.\n');
        fprintf('Cache metadata matches: %d (a mismatch alone does not prove different data)\n', ...
            isequal(final.inputStamp,[info.datenum, info.bytes]));
    end
    if isfield(final,'metricsComplete')
        fprintf('Saved metricsComplete: %s\n',mat2str(final.metricsComplete));
    end
    if isfield(combined,'waypointRangesMap') && isa(combined.waypointRangesMap,'containers.Map')
        rangesMap = combined.waypointRangesMap;
        for key = reshape(keys(rangesMap),1,[])
            ranges = rangesMap(key{1});
            fprintf('  wp%s combined ranges: %s\n',key{1},mat2str(ranges,10));
            % Historical calculateHVandIGD passed this map key directly to
            % getPopulation, which used (wptIndex-1) without numeric conversion.
            % Demonstrate the arithmetic only; do not transform saved data.
            rawKey = key{1};
            numericWaypoint = str2double(string(rawKey));
            if ischar(rawKey) && isscalar(rawKey) && isfinite(numericWaypoint) && numericWaypoint > 1
                fprintf(['    Waypoint key type=%s; historical key-1 divisor=%g; ' ...
                    'numeric waypoint-1 divisor=%g.\n'], ...
                    class(rawKey),double(rawKey)-1,numericWaypoint-1);
                fprintf(['    If the historical loader received this key directly, objective 2 ' ...
                    'was divided by %.10g times the intended divisor.\n'], ...
                    (double(rawKey)-1)/(numericWaypoint-1));
            end
            if numel(ranges) >= 5
                fprintf('    Reconstructed reference=[%.10g %.10g], offset=[%.10g 0]; not recorded HV provenance.\n', ...
                    -ranges(3),ranges(5),-ranges(3));
            end
        end
    end
    if ~isfield(final,'metrics') || ~isa(final.metrics,'containers.Map')
        fprintf('No readable metrics map here.\n'); return;
    end
    % Keep both entries if a snapshot contains both spellings; never silently
    % prefer one, combine their samples, or infer experiment IDs after renaming.
    approachNames = [ ...
        "IncWP_Unst", "IncWP_Unst"; "MaxInstabilitySel", "IncWP_Unst"; ...
        "IncWP_KP", "IncWP_KP"; "KneePointSel", "IncWP_KP"; ...
        "IncWP_Prox", "IncWP_Prox"; "MinDiffWP", "IncWP_Prox"; ...
        "IncWP_Rnd", "IncWP_Rnd"; "RandomSel", "IncWP_Rnd"];
    for key = reshape(keys(final.metrics),1,[])
        waypoint = key{1};
        methods = final.metrics(waypoint);
        rowsBefore = height(report);
        for a = 1:size(approachNames,1)
            storedApproach = approachNames(a,1);
            approach = approachNames(a,2);
            if ~hasKey(methods,storedApproach), continue; end
            values = methods(char(storedApproach));
            if ~hasKey(values,'HV')
                fprintf('  wp%s stored key %s: no readable HV entry.\n',waypoint,storedApproach);
                continue;
            end
            hv = values('HV'); hv = hv(:);
            finite = hv(isfinite(hv)); stats = [NaN NaN NaN];
            if ~isempty(finite), stats = [median(finite),min(finite),max(finite)]; end
            numbersText = "unknown (not recorded)";
            if hasKey(values,'experimentNumbers')
                numbers = values('experimentNumbers');
                numbersText = string(mat2str(numbers(:)'));
                if numel(numbers) ~= numel(hv)
                    fprintf('CHECK wp%s %s: number of experiment IDs differs from HV count.\n',waypoint,approach);
                end
            end
            report(end+1,:) = {string(finalPath),string(waypoint),approach, ...
                numel(hv),numel(finite),stats(1),stats(2),stats(3),numbersText,storedApproach};
            fprintf('  wp%s %s [stored key: %s]: n=%d, finite=%d, median=%.10g; run IDs=%s\n', ...
                waypoint,approach,storedApproach,numel(hv),numel(finite),stats(1),numbersText);
            if approach == "IncWP_Unst"
                fprintf('    Saved HV values (same order as IDs if recorded): %s\n',mat2str(hv',10));
                for field = ["HVReferencePoint","HVObjectiveOffset","HVOriginalReferencePoint"]
                    if hasKey(values,field)
                        fprintf('    Recorded %s: %s\n',field,mat2str(values(char(field)),10));
                    else
                        fprintf('    %s: not recorded\n',field);
                    end
                end
            end
        end
        if height(report) == rowsBefore
            fprintf('  wp%s: no matching HV entries; available approach keys:\n',waypoint);
            if isa(methods,'containers.Map'), disp(keys(methods)); end
        end
    end
end

function data = loadSelected(path, requested)
    data = struct();
    if ~isfile(path), fprintf('Absent: %s\n', path); return; end
    info = dir(path);
    fprintf('File: %s (%d bytes; %s)\n',path,info.bytes,info.date);
    try
        present = who('-file',path);
        selected = requested(ismember(requested,present));
        if ~isempty(selected), data = load(path,selected{:}); end
    catch err
        fprintf('Could not read MAT file: %s\n',err.message);
    end
end

function yes = hasKey(map, key)
    yes = isa(map,'containers.Map') && isKey(map,char(key));
end
