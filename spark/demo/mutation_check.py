"""
Shows that the SPARK proofs are meaningful: each mutation removes or
weakens one security rule in a copy of the sources, and GNATprove must
then fail to prove the contracts.

Run from the repository root (needs Alire):

    python spark/demo/mutation_check.py
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SPARK_DIR = Path(__file__).resolve().parent.parent

# name, file, original text, mutated text
MUTATIONS = [
    (
        "Replay check removed",
        "src/security.adb",
        "      if not Is_Fresh (Data) then\n"
        "         return (REJECT, REPLAYED_COMMAND);\n"
        "      end if;\n",
        "",
    ),
    (
        "Temperature upper bound off by one degree",
        "src/security.ads",
        "Max_Temperature : constant := 300;",
        "Max_Temperature : constant := 310;\n"
        "   Spec_Max_Temperature : constant := 300;",
    ),
    (
        "Confident ML allowed to override the rules",
        "src/security.adb",
        "      --  Reject invalid messages\n",
        "      if Data.ML.Status = ML_AVAILABLE\n"
        "        and then Data.ML.Classification = NORMAL\n"
        "        and then Data.ML.Confidence >= 0.99\n"
        "      then\n"
        "         return (ALLOW, VALID_COMMAND);\n"
        "      end if;\n\n"
        "      --  Reject invalid messages\n",
    ),
    (
        "Accepted sequence number not recorded",
        "src/security-controller.adb",
        "         C.Last_Sequence := Data.Sequence_Number;\n",
        "",
    ),
    (
        "Safe state entered without stopping the process",
        "src/security-controller.adb",
        "            C.State := STOPPED;\n",
        "",
    ),
]


def copy_sources(target):
    shutil.copytree(
        SPARK_DIR,
        target,
        ignore=shutil.ignore_patterns("obj", "lib", "bin", "demo", "proof"),
    )


def prove(directory):
    """Return True when GNATprove proves every check."""

    result = subprocess.run(
        ["alr", "-n", "exec", "--", "gnatprove", "-P", "spark_security.gpr",
         "--level=2", "--checks-as-errors=on"],
        cwd=directory,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def first_failure(output):
    for line in output.splitlines():
        if "medium:" in line or "high:" in line or "error:" in line:
            return line.strip()
    return "(see GNATprove output)"


def main():
    caught = 0

    with tempfile.TemporaryDirectory() as tmp:
        baseline = Path(tmp) / "baseline"
        copy_sources(baseline)
        proved, output = prove(baseline)
        print(f"Original code: {'all checks proved' if proved else 'NOT proved'}")
        if not proved:
            print(output)
            return 1

        for index, (name, file, original, mutated) in enumerate(MUTATIONS, 1):
            work = Path(tmp) / f"mutant{index}"
            copy_sources(work)

            path = work / file
            text = path.read_text()
            if original not in text:
                print(f"[{index}] {name}: mutation does not apply, update the script")
                return 1
            path.write_text(text.replace(original, mutated, 1))

            proved, output = prove(work)
            if proved:
                print(f"[{index}] {name}: NOT detected")
            else:
                caught += 1
                print(f"[{index}] {name}: detected")
                print(f"      {first_failure(output)}")

    print(f"\n{caught}/{len(MUTATIONS)} injected security bugs detected by GNATprove")
    return 0 if caught == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
