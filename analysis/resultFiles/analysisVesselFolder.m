function folder = analysisVesselFolder(analysisRoot, vesselName)
% Resolve flat analysis output, with fallback for existing nested results.
    folder = fullfile(analysisRoot, vesselName);
    legacy = fullfile(folder, 'AnalysedResults');
    if isfolder(legacy) && ~isfolder(fullfile(folder, 'results')) ...
            && ~isfile(fullfile(folder, 'combinedResults.mat')) ...
            && ~isfile(fullfile(folder, 'finalResults.mat')) ...
            && ~isfolder(fullfile(folder, 'plots'))
        folder = legacy;
    end
    % Older plotting functions concatenate filenames directly.
    folder = char(string(folder) + filesep);
end
