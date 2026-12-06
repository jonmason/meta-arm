TFM_PLATFORM = "arm/rse/neoverse_rd/rdv3r1"
TFM_DEBUG = "1"
EXTRA_OECMAKE += "-DTFM_PLATFORM_VARIANT=0"
DEPENDS += "python3-networkx-native"
