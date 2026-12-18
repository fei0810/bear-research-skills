"""Build the standalone Skills archive from a checked, explicit file list."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def main():
    subprocess.run([sys.executable, "-B", "scripts/sync_shared.py", "--check"], cwd=ROOT, check=True)
    version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
    dest = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "out/skills/dist" / version
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"bear-research-skills-{version}.zip"
    files = ["README.md", "LICENSE", "CHANGELOG.md", "plugin.json", "marketplace.json",
             ".claude-plugin/marketplace.json", ".claude-plugin/plugin.json"]
    for skill in sorted((ROOT / "skills").glob("bear-*/SKILL.md")):
        files.append(skill.relative_to(ROOT).as_posix())
        if skill.parent.name != "bear-research":
            for item in ("scripts/bear_search.py", "scripts/bear_evolve.py", "scripts/bear_render.py",
                         "references/search-backends.md", "references/output-system.md"):
                files.append((skill.parent / item).relative_to(ROOT).as_posix())
    if len(files) != 62:
        raise ValueError("Unexpected number of distribution files")
    with ZipFile(target, "w") as archive:
        for name in files:
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith(".py") else 0o100644) << 16
            archive.writestr(entry, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(target) as archive:
        if archive.namelist() != files or any(archive.read(p) != (ROOT / p).read_bytes() for p in files):
            raise ValueError("Distribution does not match source files")
    checksum = f"{sha256(target.read_bytes()).hexdigest()}  {target.name}\n"
    (dest / "SHA256SUMS").write_bytes(checksum.encode("ascii"))
    print(checksum, end="")


if __name__ == "__main__":
    main()
