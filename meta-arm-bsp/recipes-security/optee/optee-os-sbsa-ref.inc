COMPATIBLE_MACHINE:sbsa-ref = "sbsa-ref"

OPTEEMACHINE = "vexpress-qemu_sbsa"

# Match the secure memory described by the SBSA SPMC manifest.
EXTRA_OEMAKE:append = "${@bb.utils.contains('MACHINE_FEATURES', 'arm-ffa', ' CFG_CORE_SEL1_SPMC=y CFG_TZDRAM_START=0x20002000 CFG_TZDRAM_SIZE=0x1fbcf000', '', d)}"
