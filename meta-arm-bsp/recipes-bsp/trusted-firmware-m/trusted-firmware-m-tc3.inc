COMPATIBLE_MACHINE = "tc3"
FILESEXTRAPATHS:prepend := "${THISDIR}/files/tc3:"
SRC_URI += "file://0001-rse-match-mcuboot-key-hash-callback.patch"
TFM_PLATFORM = "arm/rse/tc/tc3"
DEPENDS += "python3-networkx-native python3-pandas-native"
EXTRA_OECMAKE += "-DMCUBOOT_IMAGE_NUMBER=4 -DRSE_GPT_SUPPORT=ON -DRSE_LOAD_NS_IMAGE=OFF"
# The debug BL2 image overflows its 60 KiB flash partition with -Og.
# TF-M adds debug symbols independently, so retain those while optimizing
# code size for this platform.
EXTRA_OECMAKE += "-DTFM_DEBUG_OPTIMISATION=OFF -DCMAKE_C_FLAGS_DEBUG=-Os"
