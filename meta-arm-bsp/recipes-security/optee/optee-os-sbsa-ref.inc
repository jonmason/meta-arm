COMPATIBLE_MACHINE:sbsa-ref = "sbsa-ref"

# Override the generic qemuall platform selected for AArch64.
OPTEEMACHINE:sbsa-ref = "vexpress-qemu_sbsa"

# The generic QEMU TF-A recipe builds OP-TEE even without arm-ffa. Use
# the SBSA SPMC layout for every build and match its secure memory map.
EXTRA_OEMAKE:append = " CFG_CORE_SEL1_SPMC=y CFG_TZDRAM_START=0x20002000 CFG_TZDRAM_SIZE=0x1fbcf000"
