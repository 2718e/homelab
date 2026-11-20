# Homelab

This project contains the Lima VM configuration formerly in the `4microvm`
directory of the harnesses repository. Run `just` commands from the project
root. The existing VM setup and usage guide is in `README.md`; references there
to `4microvm` or a harness checkout refer to this project root. Historical notes
and plans are retained in `dev_notes/` and `prompts_and_plans/`.

For nested use, the outer VM needs KVM access, Lima, QEMU, OVMF and virtiofsd.
Provisioning installs these prerequisites for newly created VMs. The standard
configuration requests 8 GiB of guest memory, so a smaller outer VM may require
a lower memory setting for an inner instance. Use a separate `LIMA_HOME` when
testing to isolate the instance and persistent disk from other Lima instances.
