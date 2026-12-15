"""Ad hoc exploration of KenPom's efficiency table through kenpompy (needs KenPom credentials).

Not part of the package: a scratch pad for trying things out. Run from the project folder:
    python scripts/scratch_efficiency.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kenpompy.summary import get_efficiency  # noqa: E402
from kenpompy.utils import login  # noqa: E402

from atstools.sources.hca import credentials  # noqa: E402

login_details = credentials()
if login_details is None:
    sys.exit("No KenPom credentials: set KENPOM_EMAIL and KENPOM_PASSWORD, or create secure/creds.txt")
efficiency = get_efficiency(login(*login_details)).set_index("Team")
print(efficiency.iloc[100])
print(efficiency.loc[["Kansas"]])
print(efficiency.to_string())
