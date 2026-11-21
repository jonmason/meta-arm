#! /usr/bin/env python3

import argparse
import datetime
import os
import pathlib
import re
import sys
import tempfile


def trim_pv(pv):
    """
    Strip anything after +git from the PV
    """
    return "".join(pv.partition("+git")[:2])

def needs_update(version, upstream):
    """Report an upgrade only when upstream is newer than the recipe."""
    import bb.utils

    if not upstream:
        return False
    if upstream.endswith("-new-commits-available"):
        return True
    return bb.utils.vercmp_string(version, upstream) < 0

def layer_path(layername: str, d) -> pathlib.Path:
    """
    Return the path to the specified layer, or None if the layer isn't present.
    """
    if not hasattr(layer_path, "cache"):
        # Don't use functools.lru_cache as we don't want d changing to invalidate the cache
        layer_path.cache = {}

    if layername in layer_path.cache:
        return layer_path.cache[layername]

    bbpath = d.getVar("BBPATH").split(":")
    pattern = d.getVar('BBFILE_PATTERN_' + layername)
    for path in reversed(sorted(bbpath)):
        if re.match(pattern, path + "/"):
            layer_path.cache[layername] = pathlib.Path(path)
            return layer_path.cache[layername]
    return None

def get_url_for_patch(layer: str, localpath: pathlib.Path, d) -> str:
    root = layer_path(layer, d)
    if root is None or not localpath.is_relative_to(root):
        return None
    relative = localpath.relative_to(root)

    # TODO: use layerindexlib
    # TODO: assumes default branch
    if layer == "core":
        return f"https://git.openembedded.org/openembedded-core/tree/meta/{relative}"
    elif layer in ("meta-arm", "meta-arm-bsp", "arm-toolchain"):
        directory = "meta-arm-toolchain" if layer == "arm-toolchain" else layer
        return f"https://git.yoctoproject.org/meta-arm/tree/{directory}/{relative}"
    else:
        print(f"WARNING: Don't know web URL for layer {layer}", file=sys.stderr)
        return None

def extract_patch_info(src_uri, d):
    """
    Parse the specified patch entry from a SRC_URI and return (base name, layer name, status) tuple
    """
    import bb.fetch, bb.utils

    info = {}
    localpath = pathlib.Path(bb.fetch.decodeurl(src_uri)[2])
    info["name"] = localpath.name
    info["layer"] = bb.utils.get_file_layer(str(localpath), d)
    info["url"] = get_url_for_patch(info["layer"], localpath, d)

    status = "Unknown"
    with open(localpath, errors="ignore") as f:
        m = re.search(r"^[\t ]*Upstream[-_ ]Status:?[\t ]*(\w*)", f.read(), re.IGNORECASE | re.MULTILINE)
        if m:
            # TODO: validate
            status = m.group(1)
    info["status"] = status
    return info

def layer_dirs():
    """Find this checkout's BitBake layers without a hard-coded layer list."""
    root = pathlib.Path(__file__).resolve().parent.parent
    return sorted(path for path in root.glob("meta-*")
                  if (path / "conf" / "layer.conf").is_file())


def all_machines(layers):
    return sorted({path.stem for layer in layers
                   for path in layer.glob("conf/machine/*.conf")})


def recipe_name(path):
    # BitBake recipe and append filenames are PN_VERSION.bb[append].
    return path.stem.rsplit("_", 1)[0].rstrip("%") if "_" in path.stem else path.stem.rstrip("%")


def compatibility_only_append(path):
    statements = [line.strip() for line in path.read_text().splitlines()
                  if line.strip() and not line.lstrip().startswith("#")]
    return bool(statements) and all(re.match(
        r"^COMPATIBLE_MACHINE(?::[^\s=]+)*\s*(?:\?=|:=|\+=|=\+|\.=|=\.|=)",
        line) for line in statements)


def all_recipes(layers):
    names = {recipe_name(path) for layer in layers
             for path in layer.glob("recipes-*/*/*.bb")}
    names.update(recipe_name(path) for layer in append_layers(layers)
                 for path in layer.rglob("*.bbappend")
                 if not compatibility_only_append(path))
    return sorted(names)


def append_layers(layers):
    return [layer for layer in layers
            if layer.name in ("meta-arm", "meta-arm-bsp")]


def upstream_key(d):
    """Cache checks only when the source and update policy are identical."""
    fields = ("PN", "PV", "SRC_URI", "SRCREV", "UPSTREAM_CHECK_COMMITS",
              "UPSTREAM_CHECK_URI", "UPSTREAM_CHECK_REGEX",
              "UPSTREAM_CHECK_GITTAGREGEX", "RECIPE_UPSTREAM_VERSION")
    return tuple(d.getVar(field) for field in fields)


def harvest_data(machines, recipes, layers):
    import bb.fetch
    import bb.tinfoil
    allowed_appends = append_layers(layers)
    with bb.tinfoil.Tinfoil() as tinfoil:
        tinfoil.prepare(config_only=True)
        corepath = layer_path("core", tinfoil.config_data)
        sys.path.append(os.path.join(corepath, "lib"))
    import oe.recipeutils
    import oe.patch

    upstream_cache = {}
    # Machines to recipes to versions
    versions = {}

    for machine in machines:
        print(f"Gathering data for {machine}...", file=sys.stderr)
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", machine):
            raise ValueError(f"Invalid machine name: {machine}")
        with tempfile.TemporaryDirectory(prefix="machine-summary-") as tempdir:
            machine_conf = pathlib.Path(tempdir) / "machine.conf"
            machine_conf.write_text(f'MACHINE = "{machine}"\n', encoding="utf-8")
            config = bb.tinfoil.TinfoilConfigParameters(
                config_only=False, quiet=2, postfile=[str(machine_conf)])
            with bb.tinfoil.Tinfoil() as tinfoil:
                versions[machine] = {}

                tinfoil.prepare(quiet=2, config_params=config)
                selected = tinfoil.config_data.getVar("MACHINE")
                if selected != machine:
                    raise RuntimeError(f"BitBake selected {selected!r} instead of {machine!r}")
                for recipe in recipes:
                    try:
                        recipe_file = tinfoil.get_recipe_file(recipe)
                    except bb.providers.NoProvider:
                        continue
                    appends = [str(path) for path in
                               tinfoil.get_file_appends(recipe_file)
                               if any(pathlib.Path(path).is_relative_to(layer)
                                      for layer in allowed_appends)
                               and not compatibility_only_append(pathlib.Path(path))]
                    if not appends and not any(
                            pathlib.Path(recipe_file).is_relative_to(layer)
                            for layer in layers):
                        continue
                    d = tinfoil.parse_recipe_file(recipe_file)

                    key = upstream_key(d)
                    if key not in upstream_cache:
                        try:
                            upstream_cache[key] = oe.recipeutils.get_recipe_upstream_version(d)
                        except (bb.fetch.FetchError, bb.fetch.NoMethodError, KeyError) as exc:
                            print(f"Cannot check upstream version of {recipe}: {exc}", file=sys.stderr)
                            upstream_cache[key] = {}
                    info = upstream_cache[key]
                    upstream = info.get("version") or None

                    details = versions[machine][recipe] = {}
                    details["recipe"] = d.getVar("PN")
                    details["version"] = trim_pv(d.getVar("PV"))
                    details["fullversion"] = d.getVar("PV")
                    details["upstream"] = upstream
                    details["needs_update"] = needs_update(
                        info.get("current_version", d.getVar("PV")), upstream)
                    details["appends"] = appends
                    details["patches"] = [extract_patch_info(p, d) for p in oe.patch.src_patches(d)]
                    details["patches_safe"] = all(
                        patch["status"] not in ("Denied", "Pending", "Unknown")
                        for patch in details["patches"])

    return versions


def recipe_groups(data, layers):
    """Show shared meta-arm recipes first; keep other shared recipes accessible."""
    arm_layer = next(layer for layer in layers if layer.name == "meta-arm")
    arm_recipes = {recipe_name(path) for path in arm_layer.glob("recipes-*/*/*.bb")}
    groups = {"arm": [], "other": []}
    for name in sorted({name for recipes in data.values() for name in recipes}):
        if len(data) > 1 and sum(name in recipes for recipes in data.values()) == 1:
            continue
        groups["arm" if name in arm_recipes else "other"].append(name)
    return groups


def render_report(data, layers, output):
    import jinja2

    output.mkdir(parents=True, exist_ok=True)
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(pathlib.Path(__file__).parent),
        extensions=["jinja2.ext.i18n"], autoescape=True,
        trim_blocks=True, lstrip_blocks=True)
    env.install_null_translations()
    context = {"timestamp": datetime.datetime.now().strftime("%c"),
               "data": data, "groups": recipe_groups(data, layers)}
    machine_only = {name for name in {n for recipes in data.values() for n in recipes}
                    if sum(name in recipes for recipes in data.values()) == 1}
    (output / "index.html").write_text(
        env.get_template("report-index.html.jinja").render(context), encoding="utf-8")
    for machine, recipes in data.items():
        (output / f"{machine}.html").write_text(
            env.get_template("report-details.html.jinja").render(
                timestamp=context["timestamp"], machine=machine, data=recipes,
                machine_only=machine_only),
            encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate a machine recipe update report")
    parser.add_argument("machines", nargs="*", help="machine names", metavar="MACHINE")
    parser.add_argument("--all-machines", action="store_true",
                        help="include every machine in this checkout")
    parser.add_argument("-o", "--output", type=pathlib.Path, required=True,
                        help="output directory")
    args = parser.parse_args()
    if not args.machines and not args.all_machines:
        parser.error("specify a machine or --all-machines")

    layers = layer_dirs()
    machines = sorted(set(args.machines) | set(all_machines(layers) if args.all_machines else []))
    if not machines:
        parser.error("no machines found")
    recipes = all_recipes(layers)
    render_report(harvest_data(machines, recipes, layers),
                  layers, args.output)
