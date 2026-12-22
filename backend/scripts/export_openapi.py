"""Write the API's OpenAPI schema to a file, for generating the frontend's types."""

import json
import sys
from pathlib import Path

from coverlane.api.app import create_app


def main() -> None:
    schema = create_app().openapi()
    Path(sys.argv[1]).write_text(json.dumps(schema, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
