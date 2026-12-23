# Flagged issues

dev_notes/agent_sec_review.md flagged some things, but this is to an extent a defence in depth exercise and some of them can't be fixed immediately without compromising usefulness.

## Necessary for usefulness

- Full access agents (well, maybe)

- ability to access new web apps from host or phone without needing to separately configure

- ability to retain the tailscale identity and database contents on recreation.

- ability for the VM to work and be reachable on tailnet even when the host is accessing internet through a VPN

## Necessary without other changes

Writable host folders, though this *could* be changed if we setup separate checkouts, though then there would be git credentials in the machine - however this is *also* a desired capability as having agents be able to manage *a* remote would be useful for productivity too.

## Possible tradeoff

unpinned deps are a supply chain risk but would need another way to automatically keep deps up to date - otherwise trading off the risk of leaving an un-updated vulnerable dependency. Existing tools like renovate for doing this assume a source control setup too and aren't fully local

## TODO list for now:

- check how secure tailscale is (e.g. restricting access to specific subset of devices not all)
- check networking on host as well, we blocked guest from accessing host but does it block local network devices (router, printer)

Maybe after that the next step is to investigate is there a secure way to *permit* agents to have gitlab, github, or something access? since that the opens up removing writable mounts and renovate *and* is a convenience gain at the same time.