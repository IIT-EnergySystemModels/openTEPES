"""A module run directly, without its package, imports the other modules from the package, so no module is loaded twice.

Each module is run as "Run Python File" in VS Code runs it: from a directory outside the repository, with the folder of the
module first on the path and no openTEPES module imported yet. Run from the repository root instead, `import openTEPES` finds
the package through the current directory, and a module whose direct run fails elsewhere passes.
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

CODE = """
import glob, os, runpy, sys
path = list(sys.path)
failed, loose = {}, {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'openTEPES', 'openTEPES*.py'))):
    for k in [k for k in sys.modules if k.startswith('openTEPES')]:
        del sys.modules[k]
    sys.path[:] = [os.path.dirname(f)] + path
    before = set(sys.modules)
    try:
        runpy.run_path(f, run_name='__direct__')
    except Exception as e:
        failed[os.path.basename(f)] = f'{type(e).__name__}: {e}'
        continue
    new = sorted(k for k in set(sys.modules) - before if k.startswith('openTEPES_'))
    if new:
        loose[os.path.basename(f)] = new
print({'failed': failed, 'loose': loose})
"""


def test_every_module_runs_as_a_file_and_imports_nothing_outside_the_package(tmp_path):
    out = subprocess.run([sys.executable, "-c", CODE, str(ROOT)], cwd=tmp_path, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "{'failed': {}, 'loose': {}}"
