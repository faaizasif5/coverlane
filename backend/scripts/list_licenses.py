"""Print the licenses of the given installed packages as JSON, or null if not installed."""

import json
import sys
from importlib.metadata import PackageNotFoundError, distribution


def license_of(name: str) -> str | None:
    try:
        metadata = distribution(name).metadata
    except PackageNotFoundError:
        return None
    classifiers = metadata.get_all("Classifier") or []
    names = [c.rsplit(" :: ", 1)[-1] for c in classifiers if c.startswith("License :: ")]
    declared = metadata.get("License-Expression") or " AND ".join(names) or metadata.get("License")
    return declared or "Unknown"


def main() -> None:
    print(json.dumps({name: license_of(name) for name in sys.argv[1:]}))


if __name__ == "__main__":
    main()
