#!/usr/bin/env python3
"""Builds the plugins of this repository and writes its Jellyfin manifest.

    plugins.py list
        The plugin slugs (folders under plugins/), as a JSON array.
    plugins.py build <slug> <dist dir>
        Fetches the plugin's source (an external repository at a pinned
        commit, or this repository), runs its tests, publishes it and writes
        <slug>_<version>.zip and <slug>_<version>.json (the release record:
        version, targetAbi, checksums) into <dist dir>.
    plugins.py manifest (--releases-url URL | --flat-url URL) <record.json>...
        The Jellyfin repository manifest of every plugin with all its
        released versions, newest first. --releases-url points each version at
        <URL>/<tag>/<zip> (GitHub releases), --flat-url at <URL>/<zip>.
    plugins.py check-bumps <base ref>
        Fails when a plugin's build inputs changed since <base ref> but its
        version did not: servers only see an update when the version grows.

Needs git and, for build, the .NET SDK.
"""
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"
# plugin.json fields shown in the catalogue; the rest describe the build.
CATALOGUE = ("guid", "name", "description", "overview", "owner", "category")
# Files under plugins/<slug>/ that do not change what is built (docs, tests).
NOT_BUILD_INPUT = {"README.md", "smoke-test.sh"}


def plugin(slug):
    return json.loads((PLUGINS / slug / "plugin.json").read_text())


def slugs():
    return sorted(p.parent.name for p in PLUGINS.glob("*/plugin.json"))


def tag(slug, version):
    return f"{slug}-v{version}"


def run(*args, cwd=None):
    print("+", " ".join(map(str, args)), file=sys.stderr, flush=True)
    subprocess.run(args, cwd=cwd, check=True)


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def project_version(csproj):
    text = csproj.read_text()
    for field in ("AssemblyVersion", "Version"):
        found = re.search(rf"<{field}>([^<]+)</{field}>", text)
        if found:
            return found.group(1).strip()
    sys.exit(f"{csproj}: no <AssemblyVersion> or <Version>")


def build(slug, dist):
    info = plugin(slug)
    version = info["version"]
    work = ROOT / ".work" / slug
    if "source" in info:
        source = work / "source"
        if not (source / ".git").exists():
            source.mkdir(parents=True, exist_ok=True)
            run("git", "init", "-q", cwd=source)
            run("git", "remote", "add", "origin",
                f"https://github.com/{info['source']['repository']}", cwd=source)
        run("git", "fetch", "-q", "--depth", "1", "origin", info["source"]["commit"], cwd=source)
        run("git", "checkout", "-q", "--force", "FETCH_HEAD", cwd=source)
    else:
        source = ROOT
    project = source / info["project"]
    csproj = next(project.glob("*.csproj"))
    built = project_version(csproj)
    if built != version:
        sys.exit(f"{slug}: plugin.json says {version} but {csproj.name} builds {built}")
    if "tests" in info:
        run("dotnet", "test", source / info["tests"], "-c", "Release")
    out = work / "out"
    run("dotnet", "publish", project, "-c", "Release", "-o", out)

    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {key: info[key] for key in CATALOGUE}
    meta.update(version=version, targetAbi=info["targetAbi"], changelog=info["changelog"],
                timestamp=timestamp, status="Active")
    dist = pathlib.Path(dist)
    dist.mkdir(parents=True, exist_ok=True)
    zip_path = dist / f"{slug}_{version}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in info["files"]:
            archive.write(out / name, name)
        archive.writestr("meta.json", json.dumps(meta, indent=2) + "\n")
    data = zip_path.read_bytes()
    record = {
        "slug": slug,
        "guid": info["guid"],
        "tag": tag(slug, version),
        "file": zip_path.name,
        "version": version,
        "targetAbi": info["targetAbi"],
        "changelog": info["changelog"],
        "timestamp": timestamp,
        # Jellyfin checks the MD5 after downloading; SHA-256 is for people.
        "checksum": hashlib.md5(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    (dist / f"{slug}_{version}.json").write_text(json.dumps(record, indent=2) + "\n")
    print(zip_path)


def manifest(args):
    mode, url, records = args[0], args[1].rstrip("/"), args[2:]
    if mode not in ("--releases-url", "--flat-url"):
        sys.exit(__doc__)
    versions = {}
    for path in records:
        record = json.loads(pathlib.Path(path).read_text())
        source = f"{url}/{record['tag']}/{record['file']}" if mode == "--releases-url" \
            else f"{url}/{record['file']}"
        versions.setdefault(record["guid"], []).append({
            "version": record["version"],
            "changelog": record["changelog"],
            "targetAbi": record["targetAbi"],
            "sourceUrl": source,
            "checksum": record["checksum"],
            "timestamp": record["timestamp"],
        })
    result = []
    for slug in slugs():
        info = plugin(slug)
        found = sorted(versions.get(info["guid"], []), key=lambda v: version_key(v["version"]),
                       reverse=True)
        if found:
            result.append({**{key: info[key] for key in CATALOGUE}, "versions": found})
    print(json.dumps(result, indent=2))


def build_inputs(info):
    return {key: value for key, value in info.items()
            if key not in CATALOGUE and key not in ("changelog",)}


def check_bumps(base):
    failed = False
    for slug in slugs():
        changed = subprocess.run(
            ["git", "diff", "--name-only", f"{base}...HEAD", "--", f"plugins/{slug}"],
            cwd=ROOT, check=True, capture_output=True, text=True).stdout.split()
        changed = [name for name in changed if pathlib.Path(name).name not in NOT_BUILD_INPUT]
        if not changed:
            continue
        old = subprocess.run(["git", "show", f"{base}:plugins/{slug}/plugin.json"],
                             cwd=ROOT, capture_output=True, text=True)
        if old.returncode != 0:
            continue  # a new plugin
        old, new = json.loads(old.stdout), plugin(slug)
        only_catalogue = changed == [f"plugins/{slug}/plugin.json"] and \
            build_inputs(old) == build_inputs(new)
        if only_catalogue:
            continue
        if version_key(new["version"]) <= version_key(old["version"]):
            print(f"::error::{slug}: {', '.join(changed)} changed but the version is still "
                  f"{new['version']}. Raise \"version\" in plugins/{slug}/plugin.json (and in "
                  "the plugin's project) so servers see the update.")
            failed = True
    sys.exit(1 if failed else 0)


def main(argv):
    if len(argv) >= 1 and argv[0] == "list":
        print(json.dumps(slugs()))
    elif len(argv) == 3 and argv[0] == "build":
        build(argv[1], argv[2])
    elif len(argv) >= 3 and argv[0] == "manifest":
        manifest(argv[1:])
    elif len(argv) == 2 and argv[0] == "check-bumps":
        check_bumps(argv[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
