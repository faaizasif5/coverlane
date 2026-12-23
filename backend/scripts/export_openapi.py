"""Writes the API schema to a file. Usage: python scripts/export_openapi.py OUTPUT"""

import json
import sys
from pathlib import Path

from pydantic import SecretStr

from coverlane.api.app import build_app
from coverlane.settings import ApiSettings


def main() -> None:
    # The schema does not depend on the settings, and nothing connects to these addresses.
    settings = ApiSettings(
        api_database_url=SecretStr("postgresql://unused@127.0.0.1/unused"),
        supabase_url="http://127.0.0.1",
        supabase_secret_key=SecretStr("sb_secret_unused"),
    )
    schema = build_app(settings).openapi()
    Path(sys.argv[1]).write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
