# Cheat sheet

Coonvenient command reference 

## for inside the vm

```sh
# start and attach to a tmux session named "r"
tmux new -s r
# attach to the tmux session when it's already started
tmux attach -t r
# start or attach
tmux new -A -s r
# Enroll from the host with just tailscale-tag after configuring access rules.
tailscale status
# start t3 code
t3 serve --tailscale-serve
# t3 second pairing for local browser
t3 pair
```