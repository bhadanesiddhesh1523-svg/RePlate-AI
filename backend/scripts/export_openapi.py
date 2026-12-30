import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    """Export FastAPI OpenAPI schema to stdout or a target file path."""
    schema = app.openapi()
    payload = json.dumps(schema, indent=2)
    if len(sys.argv) > 1:
        out_path = Path(sys.argv[1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)


if __name__ == "__main__":
    main()
