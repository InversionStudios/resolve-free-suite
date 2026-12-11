#!/usr/bin/env python3
"""Stage ffmpeg/ffprobe with their non-system dylibs for PyInstaller.

The staged layout is::

    <output>/bin/ffmpeg
    <output>/bin/ffprobe
    <output>/bin/lib/*.dylib

Every non-system dependency is copied in and rewritten to ``@loader_path``
so the tools run from inside the .app without Homebrew installed.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

SYSTEM_PREFIXES = (
    "/usr/lib/",
    "/System/Library/",
    "/Library/Apple/",
    "/System/iOSSupport/",
)
RPATH_RE = re.compile(r"path (.+?) \(offset")


def run(command: list[str]) -> str:
    return subprocess.run(
        command, check=True, capture_output=True, text=True
    ).stdout


def macho_dependencies(path: Path) -> list[str]:
    output = run(["otool", "-L", str(path)])
    dependencies = []
    for line in output.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        dependencies.append(line.split(" (compatibility version")[0].strip())
    return dependencies


def macho_rpaths(path: Path) -> list[str]:
    output = run(["otool", "-l", str(path)])
    rpaths = []
    for line in output.splitlines():
        match = RPATH_RE.search(line.strip())
        if match:
            rpaths.append(match.group(1))
    return rpaths


def is_system(dependency: str) -> bool:
    return dependency.startswith(SYSTEM_PREFIXES)


def resolve(
    dependency: str, owner: Path, executable: Path, owner_rpaths: list[str]
) -> Path | None:
    if dependency.startswith("@rpath/"):
        rest = dependency[len("@rpath/") :]
        for rpath in owner_rpaths:
            base = rpath.replace("@loader_path", str(owner.parent)).replace(
                "@executable_path", str(executable.parent)
            )
            candidate = Path(base) / rest
            if candidate.exists():
                return candidate.resolve()
        return None
    if dependency.startswith("@loader_path/"):
        return (owner.parent / dependency[len("@loader_path/") :]).resolve()
    if dependency.startswith("@executable_path/"):
        return (executable.parent / dependency[len("@executable_path/") :]).resolve()
    candidate = Path(dependency)
    return candidate.resolve() if candidate.exists() else None


class Collector:
    def __init__(self, output: Path) -> None:
        self.output = output
        self.lib_dir = output / "bin" / "lib"
        self.copied: dict[Path, Path] = {}

    def stage_tool(self, source: Path) -> Path:
        destination = self.output / "bin" / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        self._process(source.resolve(), destination, destination, is_library=False)
        return destination

    def _process(
        self, original: Path, destination: Path, executable: Path, is_library: bool
    ) -> None:
        rpaths = macho_rpaths(original)
        for dependency in macho_dependencies(original):
            if is_system(dependency):
                continue
            resolved = resolve(dependency, original, executable, rpaths)
            if resolved is None:
                raise RuntimeError(
                    f"cannot resolve {dependency!r} referenced by {original}"
                )
            library = self._stage_library(resolved, executable)
            new_name = (
                f"@loader_path/{library.name}"
                if is_library
                else f"@loader_path/lib/{library.name}"
            )
            subprocess.run(
                [
                    "install_name_tool",
                    "-change",
                    dependency,
                    new_name,
                    str(destination),
                ],
                check=True,
            )
        if is_library:
            subprocess.run(
                ["install_name_tool", "-id", f"@loader_path/{destination.name}", str(destination)],
                check=True,
            )
        self._sign(destination)

    def _stage_library(self, source: Path, executable: Path) -> Path:
        if source in self.copied:
            return self.copied[source]
        destination = self.lib_dir / source.name
        if destination.exists():
            raise RuntimeError(
                f"two different libraries are both named {source.name}: "
                f"{destination} and {source}"
            )
        self.lib_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        self.copied[source] = destination
        self._process(source, destination, executable, is_library=True)
        return destination

    @staticmethod
    def _sign(path: Path) -> None:
        subprocess.run(
            ["codesign", "--force", "--sign", "-", "--timestamp=none", str(path)],
            check=True,
            capture_output=True,
        )

    def verify(self) -> None:
        problems = []
        executables = [
            path for path in (self.output / "bin").iterdir() if path.is_file()
        ]
        for path in [*executables, *self.lib_dir.glob("*.dylib")]:
            for dependency in macho_dependencies(path):
                if is_system(dependency):
                    continue
                if not dependency.startswith("@loader_path/"):
                    problems.append(f"{path.name}: {dependency}")
                    continue
                target = (path.parent / dependency[len("@loader_path/") :]).resolve()
                if not target.exists():
                    problems.append(f"{path.name}: missing {target}")
        if problems:
            raise RuntimeError("unbundled dependencies:\n" + "\n".join(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ffmpeg", required=True, type=Path)
    parser.add_argument("--ffprobe", required=True, type=Path)
    args = parser.parse_args()

    if args.output.exists():
        shutil.rmtree(args.output)
    collector = Collector(args.output)
    for tool in (args.ffmpeg, args.ffprobe):
        staged = collector.stage_tool(tool)
        print(f"staged {staged}")
    collector.verify()
    libraries = sorted(collector.lib_dir.glob("*.dylib"))
    print(f"staged {len(libraries)} libraries")
    for library in libraries:
        print(f"  {library.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
