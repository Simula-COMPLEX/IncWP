# Python analysis

The experiment results are stored as MATLAB objects. The workflow first
copies the selected raw values into HDF5 files and then runs the analysis in
Python.

The source experiment files are not changed.

## Run from the beginning

Run every command from the repository root:

```text
/Users/karolinen/Documents/MATLAB/WPgen-extended
```

### 1. Select the experiments

Keep the selections in these two files identical:

```text
analysis/loadExperimentsStatus.m
analysisPython/loadExperimentsStatus.py
```

Every approach remains listed. Use an empty list for an approach that should
not currently be analysed.

### 2. Create the Python environment

This is only needed once. Run in Terminal:

```bash
cd /Users/karolinen/Documents/MATLAB/WPgen-extended

python3 -m venv .venv-analysis
source .venv-analysis/bin/activate
python -m pip install -r analysisPython/requirements.txt
```

For later runs, only activate the existing environment:

```bash
cd /Users/karolinen/Documents/MATLAB/WPgen-extended
source .venv-analysis/bin/activate
```

### 3. Convert the selected MATLAB results

Open MATLAB and run:

```matlab
cd("/Users/karolinen/Documents/MATLAB/WPgen-extended")
setupProject
addpath(fullfile(pwd,"analysisPython"))

exportAnalysisData( ...
    "remus100", ...
    fullfile(pwd,"experimentsData"), ...
    fullfile(pwd,"analysisData"));
```

This creates one file per selected experiment:

```text
analysisData/<vessel>/<approach>/experiment-<number>.h5
```

The conversion copies raw decisions, objectives, constraints, timestamps,
paths and angles. It does not calculate metrics or plots. It can be skipped
when the selected experiments and their source results have not changed.

### 4. Run the Python analysis

After a new conversion, recalculate everything and create the plots:

```bash
cd /Users/karolinen/Documents/MATLAB/WPgen-extended
source .venv-analysis/bin/activate

python -m analysisPython.runAnalysis remus100 --recalculate --make-plots
```

To reuse existing processed results and only run what is missing:

```bash
python -m analysisPython.runAnalysis remus100 --make-plots
```

### 5. Validate the results

```bash
python -m analysisPython.validateAnalysisResults remus100
```

A successful run ends with:

```text
RESULT: PASS WITH LIMITATIONS
```

`PASS WITH LIMITATIONS` means all automated checks passed. The listed
limitations explain comparisons that cannot be exact, such as the random
10,000-point hypervolume approximation and pixel-level figure comparison.

### 6. Find the outputs

All Python results are under:

```text
analysisPythonResults/remus100/
```

The important locations are:

```text
analysisPythonResults/remus100/results/             calculated metric data
analysisPythonResults/remus100/plots/HV/            hypervolume plots and tables
analysisPythonResults/remus100/plots/Time/          timing plots and tables
analysisPythonResults/remus100/plots/Distance/      path-classification plot
analysisPythonResults/remus100/validation-report.txt
analysisPythonResults/logs/runAnalysis-remus100.log
```

## Other vessels

Use the same steps and replace `remus100` with `nspauv` or `mariner` in both
the MATLAB export and Python commands.

## Calculated metrics

The Python pipeline calculates the same active metrics as the MATLAB
pipeline:

- missing, unstable and stable path counts;
- per-waypoint and accumulated time;
- hypervolume and reference points;
- Mann-Whitney tests and Vargha-Delaney A12;
- unique waypoint statistics;
- DBSCAN cluster statistics;
- crowding distance.

Unique-point, cluster and crowding metrics are saved in the calculated metric
data. Their MATLAB plotting calls are currently disabled, so Python does not
create additional plots for them.

## HDF5 input files

MATLAB results contain objects such as `SOLUTION` and `containers.Map` that
Python cannot reliably read directly. The HDF5 files in `analysisData` are a
Python-readable compatibility copy. They are generated data, not source code,
and should not be committed to Git.
