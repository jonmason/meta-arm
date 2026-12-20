# Machine CI tiers

The parent pipeline locks source revisions, checks out the upstream machine
configurations, and generates the machine list. The child then runs all machine
jobs before the parent's documentation, layer, selftest, toolchain, FVP
package, and report jobs. A machine added under `meta-arm` or `meta-arm-bsp`
needs a matching kas file; generation fails early if one is missing.
GitLab groups the generated jobs under their machine name in the full
pipeline graph; expanding a machine shows its compiler, libc, and test
variants.

| Level | Selected by | Linux image | Additional machine coverage |
| --- | --- | --- | --- |
| Quick | Ordinary branch pipeline | `core-image-minimal`; `poky-tiny` on supported QEMU machines | Default compiler and libc; `testimage` where a QEMU or FVP runner is configured; Corstone-1000 firmware-only (with FVP `testimage`) and TFTF builds |
| Middle | Merge request or nightly schedule | `core-image-base` | GCC/Clang × glibc/musl on every Linux machine, with each configured firmware boot path; alternate distro, Trusted Services, fTPM, UEFI Secure Boot, TF-RMM, and secure debug |
| Long | Schedule with `CI_TEST_LEVEL=long` | `core-image-full-cmdline` | Middle coverage plus LTS and latest revisions, development kernels, OP-TEE tests, and SBSA ACS |

`CI_TEST_LEVEL=quick|middle|long` can override the default on a manual or
scheduled pipeline. Configure the weekend schedule with `CI_TEST_LEVEL=long`.
Set `CI_TEST_MACHINE` on a manual pipeline to rerun one machine's jobs.
Schedules without that variable use Middle.

The generator looks for `QB_*`, `FVP_*`, and `TFM_TEST_FVP` settings in machine
configurations to decide whether to add `testimage`. Update Repositories
supplies the OE-Core and `meta-yocto-bsp` configurations to the generator.
Standalone TF-M firmware uses the TF-M testimage runner, while physical
hardware builds do not get `testimage`.

Middle and Long add a U-Boot or EDK2 label only when the machine and recipe
support it **and** CI boots through that firmware. For QEMU, the configuration
must select a firmware image and load the kernel from the disk; QEMU machines
that use runqemu's direct kernel boot get the default compiler/libc jobs
instead. For FVP, a configured firmware loader and a matching recipe are
required. Physical boards get default build jobs because CI cannot test their
boot path. Thus a bootloader that happens to build is never presented as a
boot-tested variant.

Corstone-1000 keeps `core-image-minimal` in all levels because its existing
kas configuration explicitly selects that image. Optional combinations are
listed in `generate-machine-ci.py`; a new Linux machine receives GCC Quick
and the full compiler/libc matrix in Middle and Long without adding a
hard-coded CI job. TF-M-only machines use newlib and are excluded from the
Linux compiler/libc matrix.

Quick's `poky-tiny` jobs also build `perf` as a separate target, matching the
existing `ci/poky-tiny.yml` configuration.
