#!/usr/bin/env python3
"""Generate the machine stage of a GitLab child pipeline.

Every ci/<machine>.yml with a matching ``machine:`` entry gets a baseline
job. Every Linux machine gets Clang and musl coverage in Middle and Long.
"""

import argparse
import itertools
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
CI = ROOT / "ci"
MACHINE_DIRS = (ROOT / "meta-arm/conf/machine", ROOT / "meta-arm-bsp/conf/machine",
                ROOT / "machine-configs/core/meta/conf/machine",
                ROOT / "machine-configs/meta-yocto/meta-yocto-bsp/conf/machine",
                ROOT / "core/meta/conf/machine",
                ROOT / "meta-yocto/meta-yocto-bsp/conf/machine")
IMAGE = {"quick": "core-image-minimal", "middle": "core-image-base",
         "long": "core-image-full-cmdline"}
# Corstone-1000's existing CI explicitly selects the minimal image.
IMAGE_OVERRIDES = {
    "corstone1000-fvp": "core-image-minimal",
    "corstone1000-a320-fvp": "core-image-minimal",
    "corstone1000-mps3": "core-image-minimal",
}

# Middle and Long run GCC/Clang x glibc/musl for every Linux machine.
# Bootloader variants are generated only for configured firmware boot paths.
EXTRA_TARGETS = {
    "fvp-base": ("boot-wrapper-aarch64",),
    "qemuarm64-secureboot": ("hafnium",),
    "corstone1000-fvp": ("perf",),
    "corstone1000-a320-fvp": ("perf",),
    "corstone1000-mps3": ("perf",),
}
# genericarm64's QB_ settings live in meta-yocto-bsp, outside this tree.
EXTERNAL_QEMU_MACHINES = {"genericarm64"}
# OE-Core's linux-yocto-tiny recipes accept these meta-arm CI machines.
TINY_KERNEL_MACHINES = {"qemuarm", "qemuarm64", "qemuarmv5"}
DEV_KERNEL = {"fvp-base", "genericarm64", "qemuarm64-secureboot",
              "qemuarm-secureboot", "qemuarmv5", "sbsa-ref"}


def machine_configs():
    configs = {}
    ci_machines = kas_machines()
    for directory in MACHINE_DIRS:
        for path in directory.glob("*.conf"):
            if directory not in MACHINE_DIRS[:2] and path.stem not in ci_machines:
                continue
            if path.stem not in configs:
                configs[path.stem] = path.read_text()
    return configs


def effective_config(machine, configs):
    """Include inherited machine settings needed to identify a boot path."""
    config = configs.get(machine, "")
    if machine.endswith("-secureboot"):
        config += "\n" + configs.get(machine.removesuffix("-secureboot"), "")
    for parent in re.findall(r'^require\s+conf/machine/([\w-]+)\.conf', config, re.M):
        config += "\n" + configs.get(parent, "")
    if "corstone1000" in config:
        include = ROOT / "meta-arm-bsp/conf/machine/include/corstone1000.inc"
        config += "\n" + include.read_text()
    return config


def recipe_machines(kind):
    """Read machine overrides from the in-tree firmware bbappends."""
    if kind == "u-boot":
        paths = ROOT.glob("meta-arm*/recipes-bsp/u-boot/u-boot_*.bbappend")
        pattern = r"^MACHINE_U-BOOT_REQUIRE:([\w-]+)\s*="
    else:
        paths = ROOT.glob("meta-arm*/recipes-bsp/uefi/edk2-firmware_*.bbappend")
        pattern = r"^(?:MACHINE_EDK2_REQUIRE|COMPATIBLE_MACHINE):([\w-]+)\s*="
    return {match for path in paths for match in re.findall(pattern, path.read_text(), re.M)}


def bootloaders(machine, config, supported):
    """Return firmware actually used by a configured QEMU/FVP boot."""
    qemu_boot = (bool(re.search(r'^QB_DEFAULT_BIOS\s*[?]?=\s*"(?!none)', config, re.M)) or
                 "SBSA_BOOT_FIRMWARE" in config)
    qemu_kernel_on_disk = (bool(re.search(r'^QB_DEFAULT_KERNEL\s*[?]?=\s*"none"', config, re.M)) or
                           bool(re.search(r'^QB_FSINFO\s*=.*no-kernel-in-fs', config, re.M)))
    fvp_boot = (bool(re.search(r'^FVP_CONFIG\[[^]]*flashloader[^]]*\]', config, re.M | re.I)) or
                "FIRMWARE_DEPLOYMENT" in config and
                "FVP_CONFIG[se.trustedBootROMloader.fname]" in config)
    if not (fvp_boot or (qemu_boot and qemu_kernel_on_disk)):
        return ("default",)
    overrides = set(re.findall(r'^MACHINEOVERRIDES\s*=\.\s*"([^":]+):', config, re.M))
    identities = {machine, *overrides}
    choices = []
    if identities & supported["u-boot"] or (qemu_boot and "UBOOT_MACHINE" in config):
        choices.append("u-boot")
    if identities & supported["edk2"]:
        choices.append("edk2")
    return tuple(choices) or ("default",)


def kas_machines():
    machines = {}
    for path in CI.glob("*.yml"):
        match = re.search(r"^machine:\s*(\S+)\s*$", path.read_text(), re.M)
        if match and match.group(1) == path.stem:
            machines[path.stem] = path
    return machines


def firmware_only(config):
    return bool(re.search(r"^TFM_PLATFORM\s*[?+]?=", config, re.M))


def runnable(machine, config):
    # OE-Core's QEMU machine files are outside this repository.
    return (machine.startswith("qemu") or machine in EXTERNAL_QEMU_MACHINES or
            bool(re.search(r"^(?:QB_|FVP_|TFM_TEST_FVP)", config, re.M)))


def emit_job(name, fragments, target, allow_failure=False):
    values = {
        "CI_KAS_FILES": ":".join(f"ci/{part}.yml" for part in fragments),
    }
    if target:
        values["KAS_TARGET"] = target
    lines = [f"{json.dumps(name)}:", "  extends: .build", "  variables:"]
    lines.extend(f"    {key}: {json.dumps(value)}" for key, value in values.items())
    if allow_failure:
        lines.append("  allow_failure: true")
    return "\n".join(lines)


def jobs(level, only_machine=None):
    configs = machine_configs()
    machines = kas_machines()
    supported = {kind: recipe_machines(kind) for kind in ("u-boot", "edk2")}
    if not machines:
        raise ValueError("no ci/<machine>.yml configurations found")
    missing_configs = sorted(set(machines) - set(configs))
    if missing_configs:
        raise ValueError("missing machine configuration for: " + ", ".join(missing_configs))
    missing = sorted(set(configs) - set(machines))
    if missing:
        raise ValueError("missing kas configuration for: " + ", ".join(missing))
    if only_machine and only_machine not in machines:
        raise ValueError(f"unknown CI machine: {only_machine}")
    result = {}

    def add(machine, label="", fragments=(), target=None, optional=False):
        config = effective_config(machine, configs)
        base = [machine, *fragments]
        tests = False
        if firmware_only(config):
            if runnable(machine, config) and "tfm-tests" not in base:
                base.append("tfm-tests")
                tests = True
        else:
            targets = [IMAGE_OVERRIDES.get(machine, IMAGE[level]),
                       *EXTRA_TARGETS.get(machine, ())]
            if "poky-tiny" in fragments:
                targets.append("perf")
            target = target or " ".join(targets)
            if runnable(machine, config) and "testimage" not in base and not optional:
                base.append("testimage")
                tests = True
        variants = label.split()
        if tests:
            variants.append("testimage")
        variant = ", ".join(variants)
        name = f"{machine}: [{variant}]" if variant else machine
        if name in result:
            raise ValueError(f"duplicate job {name}")
        result[name] = emit_job(name, base, target,
                                allow_failure="linux-yocto-dev" in fragments)

    for machine in sorted(machines):
        if only_machine and machine != only_machine:
            continue
        config = effective_config(machine, configs)
        if firmware_only(config):
            add(machine)
            if level == "long":
                add(machine, "lts", ("lts-revisions",))
            continue

        if machine in {"corstone1000-fvp", "corstone1000-a320-fvp", "corstone1000-mps3"}:
            add(machine, "firmware-only", ("corstone1000-firmware-only",),
                target="corstone1000-flash-firmware-image perf",
                optional=machine == "corstone1000-mps3")
            if machine == "corstone1000-mps3":
                add(machine, "tftf", ("corstone1000-firmware-only", "tftf"),
                    target="corstone1000-flash-firmware-image perf", optional=True)
            else:
                add(machine, "tftf", ("tftf",), optional=True)

        if level == "quick":
            fragments = []
            if machine in TINY_KERNEL_MACHINES:
                fragments.append("poky-tiny")
            if re.search(r"^FVP_EXE", config, re.M):
                fragments.append("quick-fvp-tests")
            add(machine, fragments=tuple(fragments))
            continue

        compilers = ("gcc", "clang")
        libcs = ("glibc", "musl")
        for compiler, libc, bootloader in itertools.product(
                compilers, libcs, bootloaders(machine, config, supported)):
            options = [compiler, libc, bootloader]
            fragments = tuple(x for x in options if x != "default")
            add(machine, " ".join(x for x in options if x != "default"), fragments)

        # Platform and security tests that currently have dedicated CI jobs.
        if machine == "fvp-base":
            add(machine, "trusted-services", ("fvp-base-ts",))
        if machine == "qemuarm64-secureboot":
            add(machine, "trusted-services", ("qemuarm64-secureboot-ts",))
            add(machine, "uefi-secureboot", ("uefi-secureboot",))
        if machine in {"qemuarm-secureboot", "qemuarm64-secureboot"}:
            add(machine, "ftpm", ("ftpm-tests",))
        if machine in {"qemuarm-secureboot", "sbsa-ref"}:
            add(machine, "poky-altcfg", ("poky-altcfg",))
        if machine == "qemuarm64":
            add(machine, "tf-rmm", ("tf-rmm",), target="trusted-firmware-rmm", optional=True)
        if machine == "corstone1000-mps3":
            add(machine, "secure-debug", ("secure-debug",), optional=True)

        if level != "long":
            continue
        if machine == "fvp-base":
            add(machine, "lts", ("lts-revisions",))
            add(machine, "latest", ("latest-revisions",))
        if machine in DEV_KERNEL:
            add(machine, "linux-yocto-dev", ("linux-yocto-dev",))
        if machine in {"qemuarm-secureboot", "qemuarm64-secureboot"}:
            add(machine, "optee", ("optee-tests",))
        if machine == "sbsa-ref":
            add(machine, "u-boot-optee", ("u-boot", "sbsa-ref-optee"))
            add(machine, "sbsa-acs", target="sbsa-acs", optional=True)

    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--level", choices=tuple(IMAGE), required=True)
    parser.add_argument("--machine", help="generate jobs for one machine")
    args = parser.parse_args()
    generated = jobs(args.level, args.machine)
    print("workflow:\n  name: Generated Machine Tests")
    print("stages: [Machine Tests]")
    for job in generated.values():
        print(job)
    print(f"Generated {len(generated)} {args.level} jobs", file=sys.stderr)


if __name__ == "__main__":
    main()
