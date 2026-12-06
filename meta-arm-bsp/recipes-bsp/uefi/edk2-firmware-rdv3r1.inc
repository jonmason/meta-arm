# RD V3 R1 specific EDK2 configurations
EDK2_BUILD_RELEASE = "0"
EDK2_PLATFORM      = "RdV3R1"
EDK2_PLATFORM_DSC  = "Platform/ARM/SgiPkg/RdV3R1/RdV3R1.dsc"
EDK2_BIN_NAME      = "BL33_AP_UEFI.fd"

COMPATIBLE_MACHINE = "rdv3r1"

SRC_URI:append = " file://rdn2/0001-Changes-in-acpica-20260408-are-now-causing-issues-wi.patch;patchdir=edk2-platforms"
require recipes-bsp/uefi/edk2-firmware-rd-virtio.inc
SRC_URI:append = " file://0003-Platform-Sgi-fix-RdV3R1-SoC-expansion-SMMU-index.patch;patchdir=edk2-platforms"
SRC_URI:append = " file://0004-Platform-Sgi-describe-RdV3R1-virtio-RNG-to-ACPI.patch;patchdir=edk2-platforms"
