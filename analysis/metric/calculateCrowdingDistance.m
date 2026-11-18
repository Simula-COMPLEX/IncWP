function metrics = calculateCrowdingDistance(metrics, experimentInfoMap, approachSortedInfoMap)
    for waypointKey = metrics.keys()
        wptIndex = waypointKey{:};
        waypointMetrics = metrics(wptIndex);
        for approachKey = experimentInfoMap.keys()
            approachName = approachKey{:};
            experimentNumbers = experimentInfoMap(approachName);
            waypointInfo = approachSortedInfoMap(approachName);
            experiments = waypointInfo(wptIndex);
            meanDistances = NaN(numel(experimentNumbers),1);

            for experimentIdx = 1:numel(experimentNumbers)
                experiment = experiments(string(experimentNumbers(experimentIdx)));
                objectives = experiment('objectives,');
                eligible = all(isfinite(objectives),2) & abs(objectives(:,1)) <= 1e8;
                objectives = objectives(eligible,:);
                if ~isempty(objectives)
                    distances = CrowdingDistance(objectives);
                    distances = distances(isfinite(distances));
                    if ~isempty(distances)
                        meanDistances(experimentIdx) = mean(distances);
                    end
                end
            end

            approachMetric = waypointMetrics(approachName);
            approachMetric('crowdingDistance') = meanDistances;
            approachMetric('crowdingExperimentNumbers') = experimentNumbers;
            waypointMetrics(approachName) = approachMetric;
        end
        metrics(wptIndex) = waypointMetrics;
    end
end
