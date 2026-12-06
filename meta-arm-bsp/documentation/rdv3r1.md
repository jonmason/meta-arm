# RDV3R1 CPU startup limitation

The RDV3R1 model exposes 28 CPUs, numbered 0 through 27. CPUs 0 through 13
are on the first chip; CPUs 14 through 27 are on the second chip.

Early Linux startup can stall while bringing up the second chip. In the
December 2026 investigation, Linux completed startup of CPU13, then waited
for CPU14. TF-A reported a successful PSCI CPU_ON request and reached its
nonsecure handoff for CPU14, but Linux did not report entry to its secondary
C startup routine. Cleaning the Linux startup data to the point of
coherency did not change the failure. The exact point of the stall remains
unknown.

For now, the kernel boots CPUs 0 through 13 with `maxcpus=14`. CPUs 14
through 27 remain possible but offline, and the image does not automatically
start them later. This lets the first chip run while cross-chip startup is
investigated. A future update should trace CPU14 across the TF-A to Linux
handoff, resolve the stall, and restore all 28 CPUs at boot.
