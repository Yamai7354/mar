"""Makes ``quickstart_app`` importable for this directory's own tests
without installing it as a package -- see the README for why this proof
deliberately isn't part of the ``agent_runtime`` distribution."""

from __future__ import annotations

import sys
from pathlib import Path

_QUICKSTART_ROOT = Path(__file__).resolve().parent.parent
if str(_QUICKSTART_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUICKSTART_ROOT))
