#!/usr/bin/env python3
"""Policy checks for the generated CI machine jobs."""

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


path = Path(__file__).with_name("generate-machine-ci.py")
spec = importlib.util.spec_from_file_location("machine_ci", path)
machine_ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(machine_ci)


class GeneratedJobs(unittest.TestCase):
    def setUp(self):
        # Model the two upstream repositories supplied by Update Repositories.
        self.configs = tempfile.TemporaryDirectory()
        directory = Path(self.configs.name)
        for name, content in {
            "qemuarm": 'UBOOT_MACHINE = "qemu_arm_defconfig"\n',
            "qemuarm64": 'UBOOT_MACHINE = "qemu_arm64_defconfig"\n',
            "qemuarmv5": 'QB_MACHINE = "-machine versatilepb"\n',
            "genericarm64": ('UBOOT_MACHINE = "qemu_arm64_defconfig"\n'
                             'QB_DEFAULT_BIOS = "u-boot.bin"\n'
                             'QB_DEFAULT_KERNEL = "none"\n'),
        }.items():
            (directory / f"{name}.conf").write_text(content)
        self.machine_dirs = patch.object(machine_ci, "MACHINE_DIRS",
                                         (*machine_ci.MACHINE_DIRS, directory))
        self.machine_dirs.start()

    def tearDown(self):
        self.machine_dirs.stop()
        self.configs.cleanup()

    def test_bootloader_requires_firmware_boot(self):
        supported = {kind: machine_ci.recipe_machines(kind)
                     for kind in ("u-boot", "edk2")}
        configs = machine_ci.machine_configs()
        self.assertEqual(machine_ci.bootloaders(
            "qemuarm64", machine_ci.effective_config("qemuarm64", configs), supported),
            ("default",))
        self.assertEqual(machine_ci.bootloaders(
            "genericarm64", machine_ci.effective_config("genericarm64", configs), supported),
            ("u-boot",))
        self.assertEqual(machine_ci.bootloaders(
            "qemuarm64-secureboot",
            machine_ci.effective_config("qemuarm64-secureboot", configs), supported),
            ("u-boot", "edk2"))
        self.assertEqual(machine_ci.bootloaders(
            "sbsa-ref", machine_ci.effective_config("sbsa-ref", configs), supported),
            ("u-boot", "edk2"))
        self.assertEqual(machine_ci.bootloaders(
            "qemuarm-secureboot",
            machine_ci.effective_config("qemuarm-secureboot", configs), supported),
            ("u-boot",))
        self.assertEqual(machine_ci.bootloaders(
            "juno", machine_ci.effective_config("juno", configs), supported),
            ("default",))
        self.assertEqual(machine_ci.bootloaders(
            "new-fvp", 'UBOOT_MACHINE = "new_defconfig"\n'
                       'FVP_CONFIG[board.flashloader0.fname] = "fip.bin"\n',
            {"u-boot": {"new-fvp"}, "edk2": set()}), ("u-boot",))

    def test_runtime_detection(self):
        self.assertTrue(machine_ci.runnable("board", 'QB_MACHINE = "-machine virt"'))
        self.assertTrue(machine_ci.runnable("board", 'FVP_EXE = "FVP_Board"'))
        self.assertTrue(machine_ci.runnable("board", 'TFM_TEST_FVP = "FVP_Board"'))
        self.assertFalse(machine_ci.runnable("juno", ""))

    def test_baselines_follow_discovered_machines(self):
        configs = machine_ci.machine_configs()
        for level in machine_ci.IMAGE:
            jobs = machine_ci.jobs(level)
            for machine in machine_ci.kas_machines():
                self.assertTrue(any(name == machine or name.startswith(f"{machine}: [")
                                    for name in jobs), machine)
            self.assertFalse(any("musca" in name for name in jobs))
            self.assertEqual(set(configs) - set(machine_ci.kas_machines()), set())

    def test_one_machine_for_manual_rerun(self):
        jobs = machine_ci.jobs("long", "sbsa-ref")
        self.assertTrue(jobs)
        self.assertTrue(all(name.startswith("sbsa-ref:") for name in jobs))
        self.assertIn("sbsa-ref: [u-boot-optee, testimage]", jobs)
        with self.assertRaisesRegex(ValueError, "unknown CI machine"):
            machine_ci.jobs("long", "unknown-machine")

    def test_tiers_place_special_tests(self):
        quick = machine_ci.jobs("quick")
        middle = machine_ci.jobs("middle")
        long = machine_ci.jobs("long")
        self.assertEqual(len(quick), len(machine_ci.kas_machines()) + 6)
        configs = machine_ci.machine_configs()
        for machine in machine_ci.kas_machines():
            config = configs.get(machine, "")
            name = (f"{machine}: [testimage]" if machine_ci.runnable(machine, config)
                    else machine)
            self.assertIn(name, quick)
            self.assertNotIn("ci/gcc.yml", quick[name])
            self.assertNotIn("ci/glibc.yml", quick[name])
            self.assertNotIn("KAS_DISTRO:", quick[name])
            if machine_ci.firmware_only(config):
                self.assertNotIn("KAS_TARGET:", quick[name])
                if machine_ci.runnable(machine, config):
                    self.assertIn("ci/tfm-tests.yml", quick[name])
                continue
            if machine_ci.runnable(machine, config):
                self.assertIn("ci/testimage.yml", quick[name])
            if machine in machine_ci.TINY_KERNEL_MACHINES:
                self.assertIn("ci/poky-tiny.yml", quick[name])
                self.assertIn('KAS_TARGET: "core-image-minimal perf"', quick[name])
            else:
                self.assertNotIn("ci/poky-tiny.yml", quick[name])
            if "FVP_EXE" in config:
                self.assertIn("ci/quick-fvp-tests.yml", quick[name])
            for level, jobs in (("middle", middle), ("long", long)):
                bootloaders = machine_ci.bootloaders(
                    machine, machine_ci.effective_config(machine, configs),
                    {kind: machine_ci.recipe_machines(kind)
                     for kind in ("u-boot", "edk2")})
                for compiler in ("gcc", "clang"):
                    for libc in ("glibc", "musl"):
                        for bootloader in bootloaders:
                            suffix = f", {bootloader}" if bootloader != "default" else ""
                            self.assertIn(
                                f"{machine}: [{compiler}, {libc}{suffix}" +
                                (", testimage]" if machine_ci.runnable(machine, config)
                                 else "]"), jobs)
        self.assertIn("sbsa-ref: [clang, musl, u-boot, testimage]", long)
        self.assertNotIn("ci/poky-tiny.yml", quick["sbsa-ref: [testimage]"])
        self.assertIn('KAS_TARGET: "core-image-base"',
                      middle["sbsa-ref: [gcc, glibc, edk2, testimage]"])
        self.assertIn('KAS_TARGET: "core-image-full-cmdline"',
                      long["sbsa-ref: [gcc, glibc, edk2, testimage]"])
        self.assertFalse(any("sbsa-acs" in name for name in middle))
        self.assertIn("sbsa-ref: [sbsa-acs]", long)
        self.assertFalse(any("optee" in name for name in middle))
        self.assertIn("sbsa-ref: [u-boot-optee, testimage]", long)
        self.assertIn('KAS_TARGET: "core-image-full-cmdline boot-wrapper-aarch64"',
                      long["fvp-base: [gcc, glibc, edk2, testimage]"])
        self.assertIn("ci/tfm-tests.yml", quick["mps2-an521: [testimage]"])
        self.assertIn("mps2-an521: [lts, testimage]", long)
        for level_jobs in (quick, middle, long):
            for machine in ("corstone1000-fvp", "corstone1000-a320-fvp",
                            "corstone1000-mps3"):
                firmware_name = (f"{machine}: [firmware-only, testimage]"
                                 if machine != "corstone1000-mps3" else
                                 f"{machine}: [firmware-only]")
                self.assertIn(firmware_name, level_jobs)
                if machine != "corstone1000-mps3":
                    self.assertIn("ci/testimage.yml", level_jobs[firmware_name])
                self.assertIn(f"{machine}: [tftf]", level_jobs)
                self.assertIn("ci/tftf.yml", level_jobs[f"{machine}: [tftf]"])
        self.assertIn("ci/corstone1000-firmware-only.yml",
                      quick["corstone1000-mps3: [tftf]"])


if __name__ == "__main__":
    unittest.main()
