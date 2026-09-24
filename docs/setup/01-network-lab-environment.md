# Component #1: Network Lab Environment

Everything needed to go from a **fresh Windows laptop** (nothing
installed) to a working Nokia SR Linux lab + Kubernetes underlay.
Follow the numbered sections **in order** — each one assumes every
section before it is already done. Each section is self-contained:
**Setup → Configuration → Test → Troubleshooting Notes → Teardown**.

**Shell legend** — every section below is tagged with where its
commands run:
- 🪟 **PowerShell** — on Windows, before/outside WSL2.
- 🐧 **Containerlab distro** — inside WSL2 (`wsl -d Containerlab`).
  This is the default for sections 1–7; only exceptions are called out.
- 📦 **`sr_cli`** — inside the `srl1` container itself (reached via
  `docker exec`, which itself runs from the Containerlab distro).

## What gets installed

| # | Section | What it is | Installed by |
|---|---|---|---|
| 0 | [Prerequisites](#0-prerequisites-windows-host) | WSL2 + dedicated `Containerlab` distro | Manual (Windows) |
| 1 | [Repository](#1-repository) | This repo, cloned + synced to native WSL2 disk | Manual (`git`, `sync-to-lab.sh`) |
| 2 | [Ansible](#2-ansible) | Automation tool that installs #3–#5 for you | `apt` |
| 3 | [Docker Engine](#3-docker-engine) | Native container runtime (not Docker Desktop) | Ansible, or `containerlab.dev/setup` |
| 4 | [Containerlab](#4-containerlab) | Deploys the SR Linux lab topology | Ansible, or `containerlab.dev/setup` |
| 5 | [gnmic](#5-gnmic-gnmi-cli-client) | gNMI CLI — proves the lab is a live telemetry target | Ansible, or manual script |
| 6 | [Kubernetes (k3s)](#6-kubernetes-k3s) | Lightweight K8s — the AI/telemetry workload platform | `get.k3s.io` |
| 7 | [Cilium (CNI + BGP)](#7-cilium-cni--bgp) | CNI + BGP-peers the cluster with the lab | Cilium CLI, or Ansible (CLI only) |

**Build order:** 0 → 1 → 2 → 3 → 4 → 5 → 6 → 7. Don't skip ahead —
each Test step assumes everything before it passed.

---

## 0. Prerequisites (Windows host) — 🪟 PowerShell

*Run from Windows, before the `Containerlab` distro exists — nothing
below this is reachable from inside WSL2 yet. Every command in this
section runs in **PowerShell**, not inside any WSL2 distro.*

| # | Item | Command / Action |
|---|---|---|
| 0.1 | WSL2 ≥ 2.4.4 | 🪟 `wsl --update` then `wsl --version` |
| 0.2 | Dedicated WSL2 distro | 🪟 Download a `.wsl` release from [srl-labs/wsl-containerlab](https://github.com/srl-labs/wsl-containerlab/releases), then `wsl --install --from-file <path>.wsl`. Named `Containerlab`. |
| 0.3 | Docker Desktop WSL integration | 🪟 If Docker Desktop is installed: Settings → Resources → WSL Integration → **Containerlab: OFF** (Docker Desktop GUI, not a shell command). Skip if Docker Desktop isn't installed. |
| 0.4 | GitHub account | No command — just have one. You'll need read access to this repo now, and push access (via an SSH key generated in section 2) later. |

**Test (🪟 PowerShell):**
```powershell
wsl -d Containerlab -- echo ok   # should print "ok" -- confirms the distro boots
```

**Troubleshooting notes:**
- `wsl --install --from-file` fails / distro doesn't show up in `wsl -l -v` → re-run `wsl --update` (0.1) first; older WSL2 versions don't support `.wsl` package installs.

Everything from section 1 onward runs **inside** the `Containerlab`
distro. Open it with `wsl -d Containerlab`.

---

## 1. Repository — 🐧 Containerlab distro

*Every command in this section runs inside the `Containerlab` distro
(`wsl -d Containerlab`), even though the clone target is a
Windows-mounted path. Gets this repo onto the machine. Two copies exist by design: a
Windows-side clone (easy to browse/edit from VS Code) and a native
WSL2 copy under `~/netmind-lab` (required — SR Linux's config commit
fails against Windows-mounted `/mnt/c/...` paths, see section 4's
Troubleshooting notes).*

### Setup
```bash
sudo apt update && sudo apt install -y git rsync
git --version
rsync --version
```
`rsync` is what `sync-to-lab.sh` uses below — it's also installed by
section 2's Ansible playbook, but that playbook doesn't exist locally
until *after* this section's first sync, so it has to be installed
here too rather than assumed.

### Configuration
Clone to the Windows-mounted path (all scripts in this repo assume
this exact location):
```bash
mkdir -p /mnt/c/MyWorkSpace/AI-Projects
cd /mnt/c/MyWorkSpace/AI-Projects
git clone <this-repo's-URL> NetMind-AI
```
Use whichever auth you already have with GitHub — HTTPS (prompts for
username + a Personal Access Token) works with only read access; you
don't need the SSH key from section 2 yet, that's for push access
later.

Now do the **first sync** to the native WSL2 path — everything from
section 2 onward runs from `~/netmind-lab`, not `/mnt/c/...`:
```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
```

### Test
```bash
ls ~/netmind-lab/provisioning/ansible/bootstrap-lab-host.yml   # file exists
```

### Troubleshooting notes
- `git: command not found` → Setup step above wasn't run.
- `rsync: command not found` when running `sync-to-lab.sh` → Setup
  step above wasn't run, or was run before this doc added `rsync` to
  it — re-run `sudo apt install -y rsync`.
- `sync-to-lab.sh: No such file or directory` → the Windows-side clone
  (Configuration, first command block) didn't land at
  `/mnt/c/MyWorkSpace/AI-Projects/NetMind-AI` — check the path matches
  exactly.
- Re-run `sync-to-lab.sh` any time you pull new changes on the
  Windows-side clone — it's a one-way push into `~/netmind-lab`, not a
  live mount.

### Teardown
```bash
rm -rf ~/netmind-lab
rm -rf /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI   # only if abandoning the project entirely
```

---

## 2. Ansible — 🐧 Containerlab distro

*Installs Docker Engine, Containerlab, and gnmic (sections 3–5) in one
idempotent run instead of typing each install command by hand.*

### Setup
```bash
sudo apt update && sudo apt install -y ansible
ansible --version
```

### Configuration

**Step 1 — sync, then run the playbook.** `~/netmind-lab` only picks
up edits made on the Windows-side clone (including fixes to the
playbook itself) after a sync, never automatically:
```bash
bash ~/netmind-lab/scripts/sync-to-lab.sh
cd ~/netmind-lab/provisioning/ansible
ansible-playbook bootstrap-lab-host.yml -e "git_email=you@example.com"
```

**Step 2 — register the generated SSH key with GitHub.** The playbook
generates a personal `id_ed25519` key but can't register it — that
needs a human logged into GitHub. This is for **push** access; the
read-only clone in section 1 already worked without it.

1. Print the **public** key and copy it:
   ```bash
   cat ~/.ssh/id_ed25519.pub
   ```
2. In a browser: GitHub → your profile photo → **Settings** → **SSH and
   GPG keys** (left sidebar) → **New SSH key**. Paste the *entire*
   output from step 1 (starts with `ssh-ed25519`, ends with the email
   you passed as `git_email`) into the "Key" field. Title can be
   anything (e.g. `Containerlab WSL2 distro`).
3. Confirm it from the shell:
   ```bash
   ssh -T git@github.com
   ```
   First connection only: you'll be asked `Are you sure you want to
   continue connecting (yes/no)?` — type `yes`. A working setup then
   replies `Hi <your-username>! You've successfully authenticated...`.

### Test
The playbook prints an end-state summary for every tool it manages
(`Docker: OK — ...`, `containerlab: OK — ...`, etc.) — re-run it any
time to re-check, it's idempotent and safe on an already-bootstrapped
host. Separately, `ssh -T git@github.com` greeting you by username
(Configuration step 2.3) is the test that push access specifically
works.

### Troubleshooting notes
- Playbook not found / `ansible-playbook: command not found` → Setup
  step above wasn't run, or you're not in `~/netmind-lab/provisioning/ansible`
  (check section 1 completed first).
- **A bug you already fixed on the Windows-side repo still happens
  identically when you re-run the playbook from `~/netmind-lab`:** you
  edited/pulled the fix into the Windows-side clone but didn't sync it
  into the native copy first — `~/netmind-lab` is a one-way push
  target, not a live mount (see section 1). Run
  `bash ~/netmind-lab/scripts/sync-to-lab.sh`, then re-run.
- **`cat ~/.ssh/id_ed25519.pub` says "No such file or directory":** the
  playbook's key-generation task is conditional — it only runs if that
  file doesn't already exist (`when: not ssh_key_check.stat.exists`).
  Either the playbook hasn't been run yet (Step 1), or a key already
  exists under a different name/path — check `ls ~/.ssh/` and use
  whichever `.pub` file is there instead.
- **`ssh -T git@github.com` fails with `Permission denied
  (publickey)`:** almost always one of —
  - The key from step 1 was never actually saved on GitHub (page didn't
    submit, wrong account, etc.) — go back to Configuration step 2.2
    and confirm it now appears under Settings → SSH and GPG keys.
  - The **private** key (`id_ed25519`, no `.pub`) got pasted into
    GitHub by mistake instead of the public one — GitHub silently
    rejects a private key paste; re-copy `id_ed25519.pub` specifically.
  - Copy/paste truncated the key (missed the trailing email comment) or
    added a line break — GitHub needs the whole single-line string
    intact. Re-run `cat ~/.ssh/id_ed25519.pub` and copy the full output
    again.
- **`ssh -T git@github.com` hangs or times out** (no "Permission
  denied," just nothing): outbound port 22 is blocked on this network
  (common on corporate/hotel Wi-Fi) — GitHub supports the same auth
  over port 443 as a workaround:
  ```bash
  cat <<'EOF' >> ~/.ssh/config
  Host github.com
    Hostname ssh.github.com
    Port 443
  EOF
  ssh -T git@github.com   # retry
  ```
- Out of scope for this playbook (documented, not a bug): installing
  k3s/Cilium themselves, the Windows-side steps in section 0, and
  registering the SSH key with GitHub — see `provisioning/ansible/README.md`.

### Teardown
```bash
sudo apt-get purge -y ansible
```
Not required for a lab teardown — only relevant if removing every tool
this environment ever installed.

---

## 3. Docker Engine — 🐧 Containerlab distro

*Native Docker CE — not Docker Desktop's engine (see section 0.3 for
why that distinction matters).*

### Setup
Installed automatically by section 2. Manual/standalone install if
needed:
```bash
curl -sL https://containerlab.dev/setup | sudo -E bash -s "all"
```
(This single script installs Docker Engine **and** Containerlab
together — see section 4.)

### Configuration
Nothing further — a native install needs no extra daemon config for
this project's use.

### Test
```bash
docker version   # Client + Server should both say "Docker Engine - Community"
```

### Troubleshooting notes
- **`docker` command "works" even after Docker Engine is uninstalled:**
  WSL2 appends the Windows `PATH` to the distro's `PATH` — if Docker
  Desktop is installed on Windows, its CLI is reachable from inside the
  distro too, and silently talks to the wrong engine. Verify with
  `ls -la /usr/bin/docker` (the actual file), not by running `docker`.

### Teardown
```bash
sudo apt-get purge -y docker-ce docker-ce-cli docker-ce-rootless-extras docker-buildx-plugin docker-compose-plugin containerd.io
sudo apt-get autoremove -y --purge
sudo umount -l /var/lib/docker 2>/dev/null
sudo rm -rf /var/lib/docker /etc/docker
```
- **`rm -rf /var/lib/docker` fails with "Device or resource busy":**
  the directory is still mounted/in-use briefly right after the
  package is purged — reproducible, not a real problem. The `umount -l`
  above is the fix; run it, then retry the `rm -rf`.

---

## 4. Containerlab — 🐧 Containerlab distro

*Deploys the Nokia SR Linux 2-node topology (`srl1`, `srl2`) plus
`gnmic`/Prometheus/Grafana/Chroma as containers.*

### Setup
Installed together with Docker Engine — see section 3's Setup. Confirm:
```bash
clab version   # this project: containerlab 0.79.0
```

### Configuration
```bash
bash ~/netmind-lab/scripts/sync-to-lab.sh   # picks up any repo changes since section 1
cd ~/netmind-lab/lab/topologies
sudo clab deploy -t netmind-2node.clab.yml
```
Everyday start/stop wrappers (handle a real WSL2-restart gotcha the
raw commands don't — see Troubleshooting):
```bash
bash ~/netmind-lab/scripts/lab-up.sh
bash ~/netmind-lab/scripts/lab-down.sh
```

### Test
```bash
docker ps   # srl1, srl2, gnmic, prometheus, grafana, chroma all Up
```
(gNMI-level verification is covered in section 5, since it's testing
gnmic *against* this deployed lab.)

### Troubleshooting notes
- **`Setting permissions for file '/etc/opt/srlinux/config.tmp' failed
  [Operation not permitted]`:** you deployed from `/mnt/c/...` directly.
  WSL2's DrvFs doesn't support the POSIX permission bits SR Linux needs.
  Fix: always deploy from the native path (`~/netmind-lab/...`), never
  `/mnt/c/...` directly — this is exactly why section 1 syncs a native
  copy instead of working straight out of the Windows-mounted clone.
- **`apt` prints "Target Packages (Packages) is configured multiple
  times" on every command afterward:** the install script isn't
  idempotent about `/etc/apt/sources.list.d/netdevops.list` — re-running
  it can append a duplicate line. Fix:
  ```bash
  sudo sort -u -o /etc/apt/sources.list.d/netdevops.list /etc/apt/sources.list.d/netdevops.list
  ```
- **SR Linux nodes stuck `Exited` after a laptop/WSL2 restart, other
  containers come back fine:** a stale `rsync --delete` in the sync
  script wiping containerlab's own generated per-deploy state. Use
  `lab-up.sh` (handles this), not a raw sync + deploy. Full diagnosis:
  `lab/README.md`.

### Teardown
```bash
sudo clab destroy -t netmind-2node.clab.yml --cleanup
docker ps -a   # confirm srl1/srl2/gnmic/prometheus/grafana/chroma are gone
sudo apt-get purge -y containerlab
```

---

## 5. gnmic (gNMI CLI client) — 🐧 Containerlab distro

*Not bundled with Containerlab — used to prove the lab is a live gNMI
target, and as the telemetry collector for component #2.*

### Setup
Installed automatically by section 2. Manual install:
```bash
bash -c "$(curl -sL https://get-gnmic.openconfig.net)"
```

### Configuration
None — used directly against the deployed lab (see Test below).

### Test
```bash
gnmic -a clab-netmind-2node-srl1 -u admin -p 'NokiaSrl1!' --skip-verify capabilities
```
Default SR Linux credentials are `admin` / `NokiaSrl1!` unless
containerlab printed a randomized password in its deploy output —
check there first if login fails. A working response lists SR Linux's
full YANG model set (native `srl_nokia-*`, OpenConfig, IETF NETCONF
monitoring) plus supported encodings — that's the exit criterion
proving component #1 is ready for component #2.

### Troubleshooting notes
None specific to the CLI itself — a failed `capabilities` call almost
always traces back to section 4 (lab not deployed, or deployed from
`/mnt/c/...`) rather than gnmic.

### Teardown
```bash
sudo rm -f /usr/local/bin/gnmic
```

---

## 6. Kubernetes (k3s) — 🐧 Containerlab distro

*The K8s underlay — reserved from the start via `srl1`/`srl2`'s second
interface (`e1-2`), so Cilium can BGP-peer with the lab rather than run
as an unrelated sibling.*

### Setup
```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--flannel-backend=none --disable-network-policy --disable=traefik --disable=servicelb" sh -
```
No default CNI — Cilium replaces it (see section 7). `traefik`/
`servicelb` disabled, not needed for this lab.

### Configuration
Re-run the Ansible playbook — it detects k3s now exists and wires up a
normal-user kubeconfig:
```bash
ansible-playbook ~/netmind-lab/provisioning/ansible/bootstrap-lab-host.yml -e "git_email=you@example.com"
```
Manual equivalent:
```bash
mkdir -p ~/.kube
sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config
sudo chown "$(id -u):$(id -g)" ~/.kube/config
echo 'export KUBECONFIG=~/.kube/config' >> ~/.bashrc
export KUBECONFIG=~/.kube/config
```

### Test
```bash
kubectl get nodes   # node listed, NotReady is expected here (no CNI yet -- see section 7)
```

### Troubleshooting notes
- **Ran `kubectl get nodes` (Test) right after Setup, skipped
  Configuration:** Setup only installs k3s — it doesn't wire up
  `~/.kube/config`. `kubectl` with no kubeconfig set up at all
  typically fails with a connection-refused/localhost:8080 error, not
  the x509 error below — if you're seeing that instead, see the next
  entry.
- **`kubectl get nodes` fails with `tls: failed to verify certificate:
  x509: certificate signed by unknown authority`, but the address it's
  hitting (`https://127.0.0.1:6443`) is correct:** a **stale
  `~/.kube/config` from a previous k3s install** — `k3s-uninstall.sh`
  (section 6 Teardown) removes `/etc/rancher/k3s` but never touches
  `~/.kube/config`, so an old copy with the *previous* install's CA
  certificate can survive a full teardown/reinstall untouched. Confirm
  with `ls -la ~/.kube/config /etc/rancher/k3s/k3s.yaml` — if
  `~/.kube/config`'s timestamp predates today's reinstall, that's it.
  Fix: re-run Configuration above (either path correctly overwrites
  it — the Ansible `copy` task compares content, not just whether the
  file exists, so it refreshes a stale file exactly like a missing
  one).
- **Ran Configuration via Ansible, but `kubectl` in *this* shell still
  fails/uses the old config:** Ansible's kubeconfig wiring only
  appends the `export KUBECONFIG=...` line to `~/.bashrc` for *future*
  shells — it doesn't change your *already-open* shell's environment.
  Either open a new terminal, or run `export KUBECONFIG=~/.kube/config`
  once in the current one (the manual path above already includes
  this for exactly this reason).

### Teardown
```bash
sudo /usr/local/bin/k3s-uninstall.sh
rm -f ~/.kube/config   # k3s-uninstall.sh does NOT remove this -- see note below
kubectl get nodes   # expected to fail now -- no cluster to connect to
```
- **`k3s-uninstall.sh` doesn't remove `~/.kube/config`:** it only
  removes k3s's own files under `/etc/rancher/k3s` and `/var/lib/...`.
  Leaving the stale copy in place is exactly what causes the x509
  certificate error documented above on the *next* install — deleting
  it here (as the command above does) means a future reinstall's
  Configuration step starts from a clean slate instead of an old CA.
- **`rm -rf /var/lib/kubelet` inside the uninstall script fails with
  "Device or resource busy":** same class of issue as section 3's
  teardown. Fix:
  ```bash
  sudo umount -l /var/lib/kubelet 2>/dev/null
  sudo rm -rf /var/lib/kubelet
  ```
- **`mount | grep kubelet` shows the source as `/dev/sdd` and that
  looks like a separate disk being lost:** on most WSL2 setups it
  isn't — it's the distro's own root filesystem virtual disk, which
  every directory shows as its "device." Confirm with `lsblk`/`df -h`:
  if that device is also mounted at `/` and sized to the whole distro,
  there's nothing to remount — k3s recreates `/var/lib/kubelet` as an
  ordinary directory on reinstall.

---

## 7. Cilium (CNI + BGP) — 🐧 Containerlab distro, with one 📦 `sr_cli` step

*Replaces k3s's default CNI entirely; BGP-peers with `srl1` over the
reserved `e1-2` link so the Kubernetes Pod CIDR is real, routed network
state, not just an internal abstraction. Setup/Test/Teardown are all
🐧 Containerlab distro; Configuration step 3 below drops into 📦 `sr_cli`
partway through — watch for the marker.*

### Setup
```bash
CILIUM_CLI_VERSION=$(curl -s https://raw.githubusercontent.com/cilium/cilium-cli/main/stable.txt)
CLI_ARCH=amd64
curl -L --fail --remote-name-all "https://github.com/cilium/cilium-cli/releases/download/${CILIUM_CLI_VERSION}/cilium-linux-${CLI_ARCH}.tar.gz{,.sha256sum}"
sha256sum --check "cilium-linux-${CLI_ARCH}.tar.gz.sha256sum"
sudo tar xzvfC "cilium-linux-${CLI_ARCH}.tar.gz" /usr/local/bin
rm "cilium-linux-${CLI_ARCH}.tar.gz" "cilium-linux-${CLI_ARCH}.tar.gz.sha256sum"
cilium version
```
(Also installed automatically by section 2, once k3s's kubeconfig
exists.)

### Configuration

**1. Install Cilium with BGP enabled from the start** (fresh install —
this avoids the upgrade-path issue in Troubleshooting below):
```bash
for f in ciliumbgpclusterconfigs ciliumbgpnodeconfigs ciliumbgpnodeconfigoverrides ciliumbgppeerconfigs ciliumbgpadvertisements; do
  kubectl apply -f "https://raw.githubusercontent.com/cilium/cilium/v1.20.1/pkg/k8s/apis/cilium.io/client/crds/v2/${f}.yaml"
done
cilium install --set bgpControlPlane.enabled=true
cilium status --wait
```

**2. Fix CoreDNS** (required on this WSL2 setup — see Troubleshooting for why):
```bash
kubectl apply -f ~/netmind-lab/k8s/coredns-custom.yaml
kubectl -n kube-system rollout restart deployment coredns
```

**3. Wire the `e1-2` underlay link** (🐧 Containerlab distro, host side):
```bash
sudo ip addr add 192.168.99.1/30 dev srl1_e1-2
```
Still a manual step on every deploy — this is the WSL2 **host**-side
end of the veth pair containerlab creates for the `srl1:e1-2` ↔
`host:srl1_e1-2` link (see the topology file's link section), and that
veth is recreated fresh every deploy, so its address never persists on
its own. This is a different thing from `srl1`'s own config below.

`srl1`'s side — the `e1-2` interface/subinterface, its IP, the
`network-instance` binding, and the full eBGP peering config — is
**not** a manual `sr_cli` step anymore, but not for the reason this
section used to say. `lab/configs/srl1-bgp.cli` is wired into `srl1`'s
node definition via `startup-config:`, and that was believed closed
(`docs/roadmap/BACKLOG.md` item 38, 2026-09-22) on the assumption that
containerlab reliably applies and commits it on every boot. **Reopened
2026-09-24** — live-verified, twice, on genuinely fresh
`clab destroy --cleanup` + `clab deploy` cycles: containerlab's own
debug log shows a clean "All changes have been committed" for
`srl1-bgp.cli`, but `/etc/opt/srlinux/config.json` afterward has zero
trace of it (no `192.168.99.x`, no `ebgp-peers`, no
`autonomous-system`) — the file gets copied into the container but
whatever step is supposed to load its content into the candidate
before that commit isn't happening. Not a syntax problem in the file
(the same commands, applied by hand over `sr_cli`, are the ones this
config was originally derived from — log 63/64 — and still work).

**Actual fix, still zero manual typing:** `scripts/apply-srl1-bgp.sh`
applies the same commands directly over `sr_cli` (non-interactively,
piped via `docker exec -i`, not the known-flaky interactive-paste path)
right after deploy — `lab-up.sh` calls it automatically, so this is
still not something to remember by hand, it just isn't containerlab's
own `startup-config:` mechanism doing it. `lab/configs/srl1-bgp.cli` is
still the single source of truth for what gets applied; edit that file
if this peering ever needs to change, not the running config. To
inspect what actually landed, drop into `srl1`'s CLI read-only:
```bash
docker exec -it clab-netmind-2node-srl1 sr_cli
```
```
show network-instance default protocols bgp neighbor
```

**4. Apply the Cilium-side BGP peering config:**
```bash
kubectl apply -f ~/netmind-lab/k8s/cilium-bgp-peering.yaml
```

### Test
| Check | Command | Expect |
|---|---|---|
| Node ready | `kubectl get nodes` | `Ready` |
| Cilium healthy | `cilium status --wait` | `OK` |
| Connectivity | `cilium connectivity test` | 78/79 passing (1 known benign gap — see Troubleshooting) |
| CoreDNS healthy | `kubectl -n kube-system get pods -l k8s-app=kube-dns` | `1/1 Running`, 0 restarts |
| BGP peering up | `cilium bgp peers` | `Session State: established` |
| Pod CIDR advertised | `cilium bgp routes advertised ipv4 unicast` | Pod CIDR listed |
| `srl1` sees the route | 📦 `sr_cli`: `show network-instance default protocols bgp routes ipv4 summary` | Pod CIDR row: `u*>` (used/valid/best) |

Passing this table is the exit criterion for component #1 as a whole
— every downstream component (#2 onward) assumes this cluster exists
and is BGP-peered.

### Troubleshooting notes
- **1 of 79 `cilium connectivity test` cases fails:** a known, benign
  kernel-feature gap (`CONFIG_INET_DIAG_DESTROY`) on this WSL2 kernel —
  78/79 is the expected healthy baseline here, not a real failure.
- **CoreDNS crash-looping, every in-cluster Service-name lookup fails
  with `Could not resolve host`:** CoreDNS's upstream forwarder,
  `10.255.255.254`, is WSL2's internal DNS proxy — reachable from the
  shell, not from inside a pod's Cilium-managed network namespace
  ([microsoft/WSL#6237](https://github.com/microsoft/WSL/issues/6237)).
  Fixed by Configuration step 2 above; if skipped, apply it now. Don't
  edit k3s's own CoreDNS ConfigMap directly — it's overwritten on every
  k3s restart.
- **BGP session never establishes, but this was an *upgrade* (Cilium
  already running, BGP enabled later rather than fresh-installed with
  it on):** `cilium upgrade --set bgpControlPlane.enabled=true` flips
  the config flag but doesn't push the BGP CRDs, and the operator's
  watch loops don't self-recover once the CRDs appear after it's
  already running. Fix:
  ```bash
  kubectl -n kube-system rollout restart ds/cilium
  for f in ciliumbgpclusterconfigs ciliumbgpnodeconfigs ciliumbgpnodeconfigoverrides ciliumbgppeerconfigs ciliumbgpadvertisements; do
    kubectl apply -f "https://raw.githubusercontent.com/cilium/cilium/v1.20.1/pkg/k8s/apis/cilium.io/client/crds/v2/${f}.yaml"
  done
  kubectl -n kube-system rollout restart deployment cilium-operator
  ```
  Not an issue following Configuration above as written (fresh install,
  CRDs applied before Cilium ever starts).
- **BGP session `established` but the route isn't `u*>` (used/valid):**
  SR Linux's default eBGP import policy silently discards received
  routes from the RIB even though they're accepted onto the wire —
  `lab/configs/srl1-bgp.cli` already sets `ebgp-default-policy
  import-reject-all false` to cover this, so this shouldn't recur now
  that config is baked in; if it does, that's the line to check first
  (it was previously the one most likely to get skipped when this was
  typed by hand).
- **Subinterface stuck `Down reason: no-ip-config` despite a configured
  address:** IPv4 has its own admin-state switch under the
  subinterface, separate from the subinterface's own admin-state — both
  must be enabled. An address alone also doesn't put the interface in
  any routing table — it must be listed under `network-instance default
  interface <name>.<index>`. Both are set in `lab/configs/srl1-bgp.cli`.
- **Ran a fresh `clab deploy` and the BGP session isn't up at all, no
  errors anywhere:** check `docker exec -it clab-netmind-2node-srl1
  sr_cli` → `show network-instance default protocols bgp neighbor` —
  if it shows nothing configured, first confirm `lab/configs/srl1-bgp.cli`
  actually exists on the native `~/netmind-lab` copy and the
  `startup-config:` key in `netmind-2node.clab.yml` points at it
  correctly (a sync gap is one real cause). If both check out and it's
  still empty, this is likely the containerlab startup-config bug
  above, not a wiring gap — run `scripts/apply-srl1-bgp.sh` directly
  (or `lab-up.sh`, which now calls it automatically) rather than
  digging further into the topology file.
- **`cilium bgp peers` stuck on `active` forever, or a pod's IP is
  completely unreachable (`ping`/`curl` both time out) even though
  `cilium status` reports everything `OK`:** found live 2026-09-24,
  after a Windows/WSL2 restart. `cilium status` reporting healthy only
  means the agent process is running — it doesn't mean the agent's
  internal state (BGP sessions, per-pod eBPF endpoint programming)
  survived whatever happened to the host cleanly. Confirmed live: a
  direct `ping` to the BGP link's own address worked fine (ruling out
  basic L3/cabling), but the BGP session itself and a specific pod's
  IP were both unreachable — restarting the Cilium daemonset fixed the
  BGP session immediately:
  ```bash
  kubectl -n kube-system rollout restart ds/cilium
  kubectl -n kube-system rollout status ds/cilium
  ```
  If a specific pod is still unreachable after that (BGP came back but
  pod traffic didn't), that pod's own Cilium endpoint is the stale
  part, not the agent as a whole — recreate just that pod rather than
  the whole cluster:
  ```bash
  kubectl delete pod <pod-name>
  ```
  A Kubernetes container restart (same pod, `RESTARTS` count going up
  in `kubectl get pods`) doesn't always get a clean Cilium endpoint
  the way a full pod recreation does — check `RESTARTS`/`AGE` on a pod
  that's otherwise reporting `Running`/`Ready` before assuming the
  problem is somewhere else entirely.

### Teardown
Cilium runs as pods inside k3s — it's removed automatically by section
6's `k3s-uninstall.sh`. Only the CLI binary and the host-side link
address need separate cleanup:
```bash
sudo rm -f /usr/local/bin/cilium
sudo ip addr del 192.168.99.1/30 dev srl1_e1-2 2>/dev/null
```
The `srl1`-side interface/BGP config needs no explicit teardown — it's
wiped by section 4's `clab destroy` same as everything else in the lab,
and comes back automatically from `lab/configs/srl1-bgp.cli` the next
time `srl1` deploys, no re-typing required.

---

## 8. `netmind-proof-app` (real workload + basic hardening) — 🐧 Containerlab distro

*Section 6's `kubectl get nodes` and section 7's `cilium connectivity
test` only prove the platform itself works — neither deploys an actual
application. This closes that gap: a real 2-replica Flask app, proving
Service load-balancing through Cilium's eBPF datapath, then hardened
against real `trivy k8s`/`kube-bench` findings (`BACKLOG.md` item 39).*

### Setup
No registry — build locally, import straight into k3s's containerd:
```bash
cd ~/netmind-lab/k8s/proof-app
docker build -t netmind-proof-app:latest .
docker save netmind-proof-app:latest | sudo k3s ctr images import -
kubectl apply -f deployment.yaml -f service.yaml -f network-policy.yaml
```
`deployment.yaml` already includes the hardening found live (item 39):
non-root `securityContext`, dropped capabilities, read-only root
filesystem, resource requests/limits. `network-policy.yaml` is a
`CiliumNetworkPolicy` restricting ingress to same-namespace traffic on
8080/TCP only — nothing extra to configure.

### Test
```bash
kubectl get pods -l app=netmind-proof-app -o wide   # 2/2 Running, distinct pod IPs
kubectl get svc netmind-proof-app                     # note the ClusterIP
kubectl run curl-test --image=curlimages/curl --rm -it --restart=Never -- \
  sh -c 'for i in 1 2 3 4; do curl -s http://netmind-proof-app/info; echo; done'
```
Real proof, not just "pods say Running": the 4 `/info` responses
should show at least two distinct `pod` values — the Service actually
load-balancing across both replicas through Cilium's datapath.

### Troubleshooting notes
- **`kubectl apply -f network-policy.yaml` errors on an unknown
  kind/CRD.** `CiliumNetworkPolicy` needs Cilium already installed and
  its CRDs registered — confirm section 7 is done first
  (`kubectl get crds | grep cilium`).

### Teardown
```bash
kubectl delete -f deployment.yaml -f service.yaml -f network-policy.yaml
```
Removed automatically anyway by section 6's `k3s-uninstall.sh` if
tearing down the whole cluster.
