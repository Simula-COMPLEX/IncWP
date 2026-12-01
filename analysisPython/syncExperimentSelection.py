import argparse
import re
from pathlib import Path


APPROACHES = [
    "IncWP_KP",
    "IncWP_Rnd",
    "RandomSearch",
    "IncWP_Unst",
    "IncWP_Prox",
    "IncWP_K2Means",
    "IncWP_K3Means",
    "IncWP_K5Means",
    "FullWP10",
    "FullWP50",
    "FullWP100",
    "FullWP10_TimeCutoff",
    "FullWP50_TimeCutoff",
    "FullWP100_TimeCutoff",
]


def parseNumbers(expression, selected):
    expression = expression.strip()

    if expression == "[]":
        return []

    copied = re.fullmatch(
        r'experimentInfoMap\("([^"]+)"\)',
        expression,
    )
    if copied:
        return list(selected.get(copied.group(1), []))

    if expression.startswith("[") and expression.endswith("]"):
        expression = expression[1:-1].strip()
        if not expression:
            return []
        parts = re.split(r"[\s,]+", expression)
    else:
        parts = [expression]

    numbers = []
    for part in parts:
        values = [int(value) for value in part.split(":")]

        if len(values) == 1:
            numbers.append(values[0])
        elif len(values) == 2:
            numbers.extend(range(values[0], values[1] + 1))
        elif len(values) == 3:
            numbers.extend(range(values[0], values[2] + 1, values[1]))
        else:
            raise ValueError(f"Unsupported experiment selection: {part}")

    return numbers


def readMatlabSelection(filename):
    vessels = {}
    currentVessel = None

    for lineNumber, rawLine in enumerate(
        filename.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        line = rawLine.split("%", 1)[0].strip()
        if not line:
            continue

        vessel = re.fullmatch(r'case\s+"([^"]+)"', line)
        if vessel:
            currentVessel = vessel.group(1)
            vessels[currentVessel] = {}
            continue

        assignment = re.fullmatch(
            r'experimentInfoMap\("([^"]+)"\)\s*=\s*(.+);',
            line,
        )
        if assignment and currentVessel:
            approach = assignment.group(1)
            expression = assignment.group(2)
            try:
                vessels[currentVessel][approach] = parseNumbers(
                    expression,
                    vessels[currentVessel],
                )
            except ValueError as error:
                raise ValueError(
                    f"{filename}:{lineNumber}: {error}"
                ) from error

    if not vessels:
        raise ValueError(f"No vessel selections found in {filename}")

    for selected in vessels.values():
        for approach in APPROACHES:
            selected.setdefault(approach, [])

    return vessels


def formatNumbers(numbers):
    if not numbers:
        return "[]"
    if len(numbers) == 1:
        return f"[{numbers[0]}]"
    if numbers == list(range(numbers[0], numbers[-1] + 1)):
        return f"list(range({numbers[0]}, {numbers[-1] + 1}))"
    return repr(numbers)


def renderPython(vessels):
    lines = [
        "# Generated from analysis/loadExperimentsStatus.m.",
        "# Run: python -m analysisPython.syncExperimentSelection",
        "",
        "",
        "EXPERIMENTS = {",
    ]

    for vessel, selected in vessels.items():
        lines.append(f'    "{vessel}": {{')
        for approach in APPROACHES:
            lines.append(
                f'        "{approach}": '
                f"{formatNumbers(selected[approach])},"
            )
        lines.append("    },")

    lines.extend(
        [
            "}",
            "",
            "",
            "def loadExperimentsStatus(vesselName):",
            "    if vesselName not in EXPERIMENTS:",
            '        raise ValueError(f"Unknown vessel: {vesselName}")',
            "",
            "    return {",
            "        approach: list(numbers)",
            "        for approach, numbers in EXPERIMENTS[vesselName].items()",
            "    }",
            "",
        ]
    )

    return "\n".join(lines)


def main():
    projectRoot = Path(__file__).resolve().parent.parent
    matlabFile = projectRoot / "analysis" / "loadExperimentsStatus.m"
    pythonFile = projectRoot / "analysisPython" / "loadExperimentsStatus.py"

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()

    expected = renderPython(readMatlabSelection(matlabFile))
    current = pythonFile.read_text(encoding="utf-8")

    if arguments.check:
        if current != expected:
            raise SystemExit(
                "Experiment selections differ. Run: "
                "python -m analysisPython.syncExperimentSelection"
            )
        print("Experiment selections match.")
        return

    if current == expected:
        print("Experiment selections already match.")
        return

    temporaryFile = pythonFile.with_suffix(".py.updating")
    temporaryFile.write_text(expected, encoding="utf-8")
    temporaryFile.replace(pythonFile)
    print(f"Updated {pythonFile}")


if __name__ == "__main__":
    main()
