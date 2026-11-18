# Analysing experiment variants

After the project paths are set up, run:

```matlab
runAnalysis("remus100");
runAnalysis("remus100", "/path/to/experiment/root");
```

Select approaches and experiment numbers explicitly in `loadExperimentsStatus.m`.
It accepts only vesselName and does not scan directories or load result files. FullWP10 selects runs 1:5 for every vessel; FullWP50 selects 1:3 for REMUS100
and is excluded for the other vessels. Legacy FullWP and FullWP100 remain included
with their previous 1:30 selections. K2 and K5 are excluded until data is available.
Other approach selections remain unchanged. Edit the matching vessel case before analysis:

```matlab
experimentInfoMap("IncWP_K2Means") = [1 3 5];
experimentInfoMap("FullWP10") = 1:10;
experimentInfoMap("FullWP") = []; % excluded from analysis
```

Empty selections are removed. Missing files for an explicitly selected run are
errors, not reasons to silently exclude that run. Separate remus100, nspauv and
mariner cases keep each vessel's selections independent.
Analysis still reads selected results to calculate metrics and checks input file
metadata for stale cached results. Only experiment selection is free of file IO.

Examples of supported folder names:

- `RandomSearch-exNum1`
- `IncWP_KP-exNum1`, `IncWP_Rnd-exNum1`, `IncWP_Unst-exNum1`, `IncWP_Prox-exNum1`
- `IncWP_Kmeans-exNum1` (legacy name)
- `IncWP_K2Means-exNum1`, `IncWP_K3Means-exNum1`, `IncWP_K5Means-exNum1`
- `IncWP-K2Means-exNum1`, `IncWP-K3Means-exNum1`, `IncWP-K5Means-exNum1`
- `FullWP-exNum1` (legacy name)
- `FullWP10-exNum1`, `FullWP50-exNum1`, `FullWP100-exNum1`, `FullWP_NP100-exNum1`

Names are preserved in the results. Saved generation files and their actual row
counts determine the number of candidates; neither the population size nor the
number of K-means branches is used to guess how many generations to load.

## FullWP time limits

The default policy is `slowestIncremental`. For each experiment number, take the
longest runtime among the available incremental approaches with that number.
Each FullWP variant receives **one** additional time-limited view, for example
`FullWP100_timeLimited_slowestIncremental`.

`averageIncremental` instead uses the arithmetic mean of those incremental
runtimes, with equal weight per available approach. It also creates one view per
FullWP variant. Both policies combine approaches within the same experiment
number, not across experiment numbers. RandomSearch remains in every metric but
is not an incremental cutoff donor.

`perApproach` remains available explicitly: it creates a separate view for each
incremental donor, such as `FullWP100_timeLimited_IncWP-K2Means`. These are filters
of saved candidates; none of the policies reruns simulations.

Each donor runtime is the incremental run's `fullSearchTime` from `finalInformation.mat`.
When that value is absent, the fallback is the sum of the final elapsed search
times at its waypoints (which can exclude overhead outside the waypoint searches).
FullWP keeps candidates whose completion timestamp is **less than or equal to**
the cutoff. The same row mask applies to every waypoint's objectives, decisions,
classes, peak counts and timestamps. A partially evaluated candidate is excluded.

FullWP completion timestamps start at the search clock's zero, not the first
candidate's completion. Cumulative snapshots are sliced per generation; they are
not repeatedly appended. K-means parent mappings identify sub-search clock resets.

The unrestricted FullWP and all incremental/random approaches remain present.
No duplicate raw experiment folders or trajectories are written. Derived views
live in the analysis outputs. Unpaired FullWP run numbers produce a warning and
remain in the unrestricted results.

Other policies:

```matlab
% Default: one cutoff from the slowest incremental approach per experiment.
runAnalysis("remus100");

% One cutoff from the average incremental runtime per experiment.
runAnalysis("remus100", [], "averageIncremental");

% Optional: a separate cutoff/view for every incremental approach.
runAnalysis("remus100", [], "perApproach");

% Analyse all physical approaches, without adding derived time-limited views.
runAnalysis("remus100", [], "none");
```

## Metrics and outputs

Outputs are written beneath `analysisResults/<vessel>`.
All approaches participate in classification counts, distance/time brackets,
HV, IGD, pairwise HV statistics, unique-point metrics and clustering.

- `metricSummary.csv`: one row per approach and waypoint.
- `statisticalComparisons.csv`: every distinct approach pair, for each waypoint.
- `clusterSummary.csv` and `bracketSummary.csv`: detailed metrics for all names.
- `timeLimits.csv`: cutoff source, experiment number and retained candidate count.
- `plots/HV/StatisticalTestsAll.tex`: all pairwise comparisons.
- `StatisticalTestsFullWPset.tex` and `StatisticalTestsRandom.tex`: focused views
  of the same complete comparison table, without excluding those baselines from
  the metrics or modifying the experiment maps.
- Existing MAT result files remain available to downstream analysis code.

A cutoff before the first completion retains the approach/run with zero
candidates and HV=0; IGD and percentages without a denominator are NaN. Invalid
or zero-volume HV reference boxes are also reported as NaN. Pairwise tests use
finite available HV values. Candidate and reference fronts use the same
coordinate system for IGD. Distance brackets include their final endpoint and
count each candidate once, including missing paths.

This updates metric semantics for the earlier empty-run omission, bracket
boundary handling and inconsistent IGD coordinate shift. Recompute all approaches
together before comparing the new metrics with each other; do not mix old and new
`finalResults.mat` files.

## Plots for every selected approach

`runAnalysis` calls classification, timing, candidate extraction, time limits,
metrics and reports in order on every run. It generates plots in the final call. Both
`displayCalculatedMetricsRelevant` and the older `displayCalculatedMetrics` entry
point use the same report implementation. No approach is excluded by name.
For each waypoint, PNGs are written to `plots/allApproaches/`:

- `waypoint-XX-distributions.png`: HV, IGD and elapsed search time, with each
  approach's available/total experiment count. Unequal run counts are supported.
- `waypoint-XX-classification.png`: missing/unstable/stable candidate counts and
  percentages. Percentages use each approach's actual candidate count.
- `waypoint-XX-diversity.png`: unique-candidate percentages, cluster counts and
  clusters unique to each approach, including class-specific values.
- `waypoint-XX-bracketCounts.png`: candidate counts by distance bracket and class.
- `waypoint-XX-bracketTimes.png`: mean first occurrence time by bracket and class.

Labels retain the complete approach names, including population sizes, K values
and time-limit policy. No experiment-count cap or common population size is used.
Unavailable distribution samples are excluded numerically but their count is
shown; zero-candidate approaches remain labeled. Grey bracket cells mean
unavailable, not zero. Time plots use saved elapsed times without summing FullWP
waypoint times. Figures are created invisibly, exported and closed one at a time.
Saved results are reused when `usedSave=true` and their files exist. Use
`usedSave=false` after changing inputs, experiment selection or calculation code.
There are no automatic outdated checks. Runtime rendering still needs verification in MATLAB.

## Verification

The standalone MATLAB code checker can validate syntax without starting MATLAB:

```sh
/Applications/MATLAB_R2024a.app/bin/maca64/mlint -id analysis/runAnalysis.m
```

A synthetic regression suite covers explicit experiment selection, K-means clock resets, cutoff
boundaries, both FullWP names, empty views, retention of all approaches, and report
coverage, unequal plot sample counts, missing IGD values and figure cleanup. It does not run vessel simulations or use the real experiment data:

```matlab
results = runtests("analysis/tests/testAnalysisVariants.m");
assertSuccess(results);
```

## Unequal experiment counts

Selected run lists can have different lengths; no padding or truncation to a
common count is applied. Distribution plots show available/total samples. Other
plots label each approach with n (selected experiments), and classification
percentages use actual evaluated candidate totals. Raw counts and cluster counts
are pooled across the selected runs, so read them alongside n and percentages.
`statisticalComparisons.csv` includes SamplesA and SamplesB for the finite HV
values used in each unpaired comparison. More runs are not invented for an
approach with only three or five available experiments.

Run setupProject, then runAnalysis("remus100"), runAnalysis("nspauv") or
runAnalysis("mariner") on the machine containing the selected result folders.
Missing runs should be excluded in loadExperimentsStatus rather than discovered
or silently skipped. FullWP50 is the population-50 folder prefix.

Analysis output uses `analysisResults/<vessel>/`, including `plots/` and `results/`.
Existing nested `AnalysedResults/` folders remain readable through `analysisVesselFolder`.
Download results and plots using
`bash fileHandlingToServer/loadAnalyzedResultsFromServer.sh remus100 83`
from the project root, replacing the vessel and server as needed. The downloader
accepts flat and older nested server layouts and writes to the flat local layout.
