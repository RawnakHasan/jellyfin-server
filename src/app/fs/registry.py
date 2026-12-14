import os

from app.core.config import LibraryRoot


class RootRegistry:
    def __init__(self, roots: list[LibraryRoot]) -> None:
        self._roots = {root.id: root for root in roots}

    def get(self, root_id: str) -> LibraryRoot | None:
        return self._roots.get(root_id)

    def all(self) -> list[LibraryRoot]:
        return list(self._roots.values())

    def status(self, root: LibraryRoot) -> dict[str, object]:
        exists = root.path.is_dir()
        if not exists:
            return {"exists": False, "writable": False}
        writable = os.access(root.path, os.W_OK)
        return {"exists": True, "writable": writable}
