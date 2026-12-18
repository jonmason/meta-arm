# SBSA QEMU flash images contain TF-A BL1/FIP and U-Boot.
COMPATIBLE_MACHINE = "sbsa-ref"
DEPENDS += "acpica-native lz4-native trusted-firmware-a"
EXTRA_OEMAKE += "BINMAN_INDIRS=${RECIPE_SYSROOT}/firmware/trusted-firmware-a"

do_deploy:append() {
    install -m 644 ${B}/secure-world.rom ${DEPLOYDIR}/secure-world.rom
    install -m 644 ${B}/unsecure-world.rom ${DEPLOYDIR}/unsecure-world.rom
}
