# Machine specific configurations

MACHINE_OPTEE_OS_TADEVKIT_REQUIRE ?= ""
MACHINE_OPTEE_OS_TADEVKIT_REQUIRE:fvp-base = "optee-os-fvp-base.inc"
MACHINE_OPTEE_OS_TADEVKIT_REQUIRE:sbsa-ref = "optee-os-sbsa-ref.inc"

require ${MACHINE_OPTEE_OS_TADEVKIT_REQUIRE}
