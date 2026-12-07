# Python analysis

The Python analysis reads the existing MATLAB experiment files directly.
It does not create a second copy of the experiment data and does not change
the source files.

## Run from the beginning

Run every command from the repository root:

```text
/Users/karolinen/Documents/MATLAB/WPgen-extended
```

### 1. Select the experiments

Edit the experiment selection in:

```text
analysis/loadExperimentsStatus.m
```

Every approach remains listed. Use an empty list for an approach that should
not currently be analysed. Then update the Python selection automatically:

```bash
python3 -m analysisPython.syncExperimentSelection
```

This regenerates:

```text
analysisPython/loadExperimentsStatus.py
```

To check the selections without changing a file:

```bash
python3 -m analysisPython.syncExperimentSelection --check
```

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

### 3. Run the Python analysis

Recalculate everything and create the plots:

```bash
cd /Users/karolinen/Documents/MATLAB/WPgen-extended
source .venv-analysis/bin/activate

python -m analysisPython.runAnalysis remus100 --overwrite --make-plots
```

To reuse existing processed results and only run what is missing:

```bash
python -m analysisPython.runAnalysis remus100 --make-plots
```

The analysis saves processed data after each experiment, aggregate data after
each approach, and combined data for the complete vessel analysis. Its log
reports the completed approach and experiment number. If a run stops, restart
without `--overwrite` to continue from the saved results. Use `--overwrite`
only when every saved level should be replaced. `--recalculate` remains an
alias for `--overwrite`.

### 4. Validate the results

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

### 5. Find the outputs

All Python results are under:

```text
analysisPythonResults/remus100/
```

The important locations are:

```text
analysisPythonResults/remus100/preprocessed/        normalized data per experiment
analysisPythonResults/remus100/approaches/          one folder per approach
analysisPythonResults/remus100/results/             calculated metric data
analysisPythonResults/remus100/plots/HV/            hypervolume plots and tables
analysisPythonResults/remus100/plots/Time/          timing plots and tables
analysisPythonResults/remus100/plots/Distance/      path-classification plot
analysisPythonResults/remus100/validation-report.txt
analysisPythonResults/logs/runAnalysis-remus100.log
```

## Other vessels

Use the same steps and replace `remus100` with `nspauv` or `mariner` in the
Python commands.

## Calculated metrics

The Python pipeline calculates the same active metrics as the MATLAB
pipeline:

- missing, unstable and stable path counts;
- per-waypoint and accumulated time;
- hypervolume and reference points;
- Mann-Whitney tests and Vargha-Delaney A12;
- unique waypoint statistics;
- optional DBSCAN cluster statistics;
- crowding distance.

Unique-point and crowding metrics are saved in the calculated metric data.
Cluster metrics are saved when DBSCAN is enabled. Their MATLAB plotting calls
are currently disabled, so Python does not create additional plots for them.

DBSCAN is included by default. It can require very large amounts of memory, so
use `--skip-dbscan` to leave it for a later run. Use `--metrics-only` to restart
from the saved combined data without repeating preprocessing. A later
metrics-only run without `--skip-dbscan` adds DBSCAN to the saved metrics.

## Input files

The input is read directly from:

```text
experimentsData/<vessel>/<approach>-exNum<number>/
```

FullWP analysis uses the prepared `ObjectivesUnsplit.mat`,
`ResultsPathTypeUnSplit.mat`, and `WptIdx-resultsWpt-*` files. Incremental
analysis reads the saved population, path, and individual result files.
