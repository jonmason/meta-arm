# sbsa-ref specific TF-A support

COMPATIBLE_MACHINE = "sbsa-ref"

TFA_PLATFORM       = "qemu_sbsa"
TFA_INSTALL_TARGET = "bl1 fip"

# EDK2 packages TF-A into the SBSA flash image, so TF-A cannot use EDK2
# as BL33. The generic EDK2 CI fragment enables TFA_UEFI for other boards.
TFA_UEFI:sbsa-ref = "0"

# The generic QEMU settings use trusted DRAM; SBSA loads BL32 in SRAM.
EXTRA_OEMAKE:remove = "BL32_RAM_LOCATION=tdram"

# OP-TEE runs as the S-EL1 SPMC on QEMU SBSA.
TFA_SPD = "${@bb.utils.contains('MACHINE_FEATURES', 'arm-ffa', 'spmd', '', d)}"
TFA_SPMD_SPM_AT_SEL2 = "0"

FILESEXTRAPATHS:prepend := "${THISDIR}/files/sbsa-ref:"
SRC_URI:append = "${@bb.utils.contains('MACHINE_FEATURES', 'arm-ffa', ' file://spmc_el1_manifest_sbsa.dts', '', d)}"
EXTRA_OEMAKE:append = "${@bb.utils.contains('MACHINE_FEATURES', 'arm-ffa', ' CTX_INCLUDE_EL2_REGS=0 SPMC_OPTEE=1 QEMU_TOS_FW_CONFIG_DTS=${UNPACKDIR}/spmc_el1_manifest_sbsa.dts', '', d)}"
