import os
import re
import shutil
import sys
import sysconfig
import zipfile
from pathlib import Path

from scripts.resolve_version import resolve_dev_version


ROOT_FOLDER = Path(__file__).parent.resolve()
PACKAGE_FOLDER = ROOT_FOLDER / "src" / "pocketcalc"
VERSION_FILE = PACKAGE_FOLDER / "_version.py"
BUILD_FOLDER = ROOT_FOLDER / "build" / "artifact"
BUILD_VERSION_ENV = "POCKETCALC_BUILD_VERSION"
_UNSAFE_VERSION_CHARS = re.compile(r"[^0-9A-Za-z._+-]")


def resolve_version() -> str:
    released = _UNSAFE_VERSION_CHARS.sub("", os.getenv(BUILD_VERSION_ENV, "").strip())
    if released:
        return released.removeprefix("v")
    return resolve_dev_version(ROOT_FOLDER)


def write_version_file(version: str) -> None:
    VERSION_FILE.write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    print(f"Stamped version: {version}")


def build_archive(version: str) -> Path:
    if BUILD_FOLDER.exists():
        shutil.rmtree(BUILD_FOLDER)
    BUILD_FOLDER.mkdir(parents=True)
    interpreter = f"cp{sys.version_info.major}{sys.version_info.minor}"
    platform = re.sub(r"[^0-9A-Za-z]", "_", sysconfig.get_platform())
    archive = BUILD_FOLDER / f"pocketcalc-{version}-{interpreter}-{platform}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(PACKAGE_FOLDER.rglob("*.py")):
            bundle.write(path, path.relative_to(PACKAGE_FOLDER.parent))
    return archive


def main() -> int:
    try:
        version = resolve_version()
        write_version_file(version)
        archive = build_archive(version)
    except OSError as error:
        print(f"[ERROR] Build failed: {error}", file=sys.stderr)
        return 1
    print(f"Built {archive.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
