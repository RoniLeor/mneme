"""Write files so that readers never see partial content."""

from pathlib import Path


def write_atomic(path: Path, text: str) -> None:
    """Replace a file in one step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path = path.with_name(f"{path.name}.tmp")
    temporary.write_text(text)
    temporary.replace(path)
