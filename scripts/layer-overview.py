#! /usr/bin/env python3

"""
Print an overview of the layer to help writing release notes.

Output includes sublayers, machines, recipes.
"""

import argparse
import os
import pathlib
import subprocess
import sys

# TODO:
# - More human-readable output
# - Diff mode, give two revisions and list the changes

def is_layer(path, files=None):
    """
    Determine if this path looks like a layer (is a directory and contains conf/layer.conf).
    """
    if files is not None:
        return path / "conf" / "layer.conf" in files
    return path.is_dir() and (path / "conf" / "layer.conf").exists()


def glob_files(layer, pattern, files):
    if files is None:
        return layer.glob(pattern)
    depth = len(pathlib.Path(pattern).parts)
    return (path for path in files if path.is_relative_to(layer)
            and len(path.relative_to(layer).parts) == depth
            and path.relative_to(layer).match(pattern))


def print_layer(layer, files=None):
    """
    Print a summary of the layer.
    """
    print(layer.name)

    machines = sorted(glob_files(layer, "conf/machine/*.conf", files))
    if machines:
        print(" Machines")
        for m in machines:
            print(f"  {m.stem}")
        print()

    recipes = sorted(glob_files(layer, "recipes-*/*/*.bb", files), key=lambda p:p.name)
    if recipes:
        print(" Recipes")
        for r in recipes:
            if "_" in r.stem:
                pn, pv = r.stem.rsplit("_", 1)
                print(f"  {pn} {pv}")
            else:
                print(f"  {r.stem}")
        print()


parser = argparse.ArgumentParser()
parser.add_argument("repository")
parser.add_argument("revision", nargs="?")
args = parser.parse_args()

base = pathlib.Path(args.repository)
files = None
if args.revision:
    try:
        output = subprocess.check_output(
            ["git", "-C", str(base), "ls-tree", "-r", "--name-only", "-z", args.revision],
            stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode(errors="replace").strip() or str(exc)
        parser.error(f"Cannot read revision {args.revision}: {message}")
    except OSError as exc:
        parser.error(f"Cannot read revision {args.revision}: {exc}")
    files = {base / pathlib.Path(os.fsdecode(path))
             for path in output.split(b"\0") if path}

if is_layer(base, files):
    print_layer(base, files)
else:
    if files is None:
        sublayers = sorted(p for p in base.glob("meta-*") if is_layer(p))
    else:
        sublayers = sorted({p.parent.parent for p in files
                            if p.name == "layer.conf" and p.parent.name == "conf"
                            and p.parent.parent.parent == base
                            and p.parent.parent.name.startswith("meta-")})
    if sublayers:
        print("Sub-Layers")
        for l in sublayers:
            print(f" {l.name}")
        print()

        for layer in sublayers:
            print_layer(layer, files)
    else:
        print(f"No layers found in {base}", file=sys.stderr)
        sys.exit(1)
