# RD V3 specific EDK2 configurations
EDK2_BUILD_RELEASE = "0"
EDK2_PLATFORM      = "RdV3"
EDK2_PLATFORM_DSC  = "Platform/ARM/SgiPkg/RdV3/RdV3.dsc"
EDK2_BIN_NAME      = "BL33_AP_UEFI.fd"

COMPATIBLE_MACHINE = "rdv3"

SRC_URI:append = " file://rdn2/0001-Changes-in-acpica-20260408-are-now-causing-issues-wi.patch;patchdir=edk2-platforms"
require recipes-bsp/uefi/edk2-firmware-rd-virtio.inc
