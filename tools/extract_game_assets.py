"""Extract only catalog metadata from game paks using repak on Linux or Windows."""
import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess


def catalog_entries(listing: str) -> list[str]:
    entries = []
    for entry in listing.splitlines():
        path = PurePosixPath(entry)
        if path.parts[:2] != ("FSD", "Content"):
            continue
        if ".." in path.parts or "\\" in entry or ":" in entry:
            raise ValueError(f"Unsafe pak entry: {entry}")
        localization = (path.parts[:4] == ("FSD", "Content", "Localization", "Game")
                        and path.name == "Game.locres")
        metadata = path.suffix in (".uasset", ".uexp") and (
            path.name.startswith(("OSB_", "OC_", "VAN_", "SKN_"))
            or ("VictoryPoses/Released/" in entry and path.name.startswith("VP_"))
            or re.fullmatch(r"Season_\d{2}", path.stem) is not None
        )
        if localization or metadata:
            entries.append(entry)
    return sorted(set(entries))


def extract(repak: str, paks: list[Path], output: Path) -> int:
    # Resolve before mkdir: output must not be inside any source installation.
    output = output.resolve()
    paks = [pak.resolve(strict=True) for pak in paks]
    for pak in paks:
        installation = next((p.parent for p in pak.parents if p.name == "FSD"), pak.parent)
        if output.is_relative_to(installation):
            raise ValueError("Extraction output must be outside the game installation")
    selections = []
    for pak in paks:
        result = subprocess.run([repak, "list", str(pak)], check=True,
                                capture_output=True, text=True, encoding="utf-8")
        selections.append((pak, catalog_entries(result.stdout)))
    total = sum(len(entries) for _, entries in selections)
    if not total:
        raise ValueError("No DRG catalog assets found in the selected paks")
    output.mkdir(parents=True, exist_ok=False)
    for pak, entries in selections:
        base = [repak, "unpack", str(pak), "--output", str(output), "--force", "--quiet"]
        command = list(base)
        size = len(subprocess.list2cmdline(command))
        for entry in entries:
            added = len(entry) + 8
            if size + added > 16000:
                subprocess.run(command, check=True)
                command = list(base)
                size = len(subprocess.list2cmdline(command))
            command.extend(["--include", entry])
            size += added
        if len(command) > len(base):
            subprocess.run(command, check=True)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repak", default="repak")
    parser.add_argument("--pak", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    count = extract(args.repak, args.pak, args.output)
    print(f"Extracted {count} metadata entries into {args.output}")


if __name__ == "__main__":
    main()
