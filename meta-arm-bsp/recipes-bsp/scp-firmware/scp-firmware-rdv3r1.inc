# RD V3 R1 specific SCP configurations and build instructions

COMPATIBLE_MACHINE:rdv3r1 = "rdv3r1"
SCP_PRODUCT_GROUP = "neoverse-rd"
SCP_PLATFORM = "rdv3r1"
SCP_DEBUG = "1"
FW_TARGETS = "scp mcp lcp"
FW_INSTALL = "ramfw"

EXTRA_OECMAKE += "-D SCP_PLATFORM_VARIANT=0"
EXTRA_OECMAKE += "-D PLAT_RESET_TO_BL31=0"

SCP_LOG_LEVEL = "INFO"
