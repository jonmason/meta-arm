# RD V3 specific SCP configurations and build instructions

COMPATIBLE_MACHINE:rdv3 = "rdv3"
SCP_PRODUCT_GROUP = "neoverse-rd"
SCP_PLATFORM = "rdv3"
SCP_DEBUG = "1"
FW_TARGETS = "scp mcp lcp"
FW_INSTALL = "ramfw"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://0001-rdv3-Wait-longer-for-RSE-SYSTOP-sync.patch"

EXTRA_OECMAKE += "-D SCP_PLATFORM_VARIANT=0"
EXTRA_OECMAKE += "-D PLAT_RESET_TO_BL31=0"

SCP_LOG_LEVEL = "INFO"
