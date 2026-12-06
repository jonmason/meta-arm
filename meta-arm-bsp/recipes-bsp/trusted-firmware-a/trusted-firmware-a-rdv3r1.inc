# RD V3 R1 specific TFA support

COMPATIBLE_MACHINE = "rdv3r1"
TFA_PLATFORM       = "rdv3r1"
TFA_BUILD_TARGET   = "all fip"
TFA_INSTALL_TARGET = "bl1 fip"
TFA_DEBUG          = "1"
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append = " file://rdv3r1-trace-psci-on.patch"
TFA_MBEDTLS        = "1"
TFA_UBOOT          = "0"
TFA_UEFI           = "1"

EXTRA_OEMAKE += "RME_GPT_BITLOCK_BLOCK=0"
EXTRA_OEMAKE += "NRD_PLATFORM_VARIANT=0 NRD_CHIP_COUNT=2"
EXTRA_OEMAKE += "ENABLE_RME=1"
EXTRA_OEMAKE += "ENABLE_BRBE_FOR_NS=1"
EXTRA_OEMAKE += "RMM=${RECIPE_SYSROOT}/firmware/rmm.img"
EXTRA_OEMAKE += "COT=cca MEASURED_BOOT=1 PLAT_RESET_TO_BL31=0"
DEPENDS += "trusted-firmware-rmm"
EXTRA_OEMAKE += "CTX_INCLUDE_PAUTH_REGS=1 BRANCH_PROTECTION=1 CTX_INCLUDE_MTE_REGS=1"


EXTRA_OEMAKE += "TRUSTED_BOARD_BOOT=1 GENERATE_COT=1 ARM_ROTPK_LOCATION=devel_rsa \
                     ROT_KEY=plat/arm/board/common/rotpk/arm_rotprivk_rsa.pem"

# Use the provided cot-dt2c instead of TF-A's Poetry environment.
EXTRA_OEMAKE += "host-poetry=''"
DEPENDS += "cot-dt2c-native"
