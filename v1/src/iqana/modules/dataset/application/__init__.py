"""Application layer.

The concrete workflow lives below ``application.analyze``. The module aliases
below preserve imports for older integrations while keeping the filesystem
hierarchy centred on the Analyze use case.
"""

import sys

from iqana.modules.dataset.application.analyze import contexter
from iqana.modules.dataset.application.analyze import ports

for _name, _module in {
    "contexter": contexter,
    "ports": ports,
}.items():
    sys.modules[f"{__name__}.{_name}"] = _module
