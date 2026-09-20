# CI/CD + Helm (BACKLOG.md item 44)

Component #5 (anomaly detection) moved off containerlab and onto the
real k3s cluster, deployed by a real CI pipeline instead of a hand-run
`docker build`. Two one-time installs are needed on the `Containerlab`
WSL2 distro before this works: **Helm** itself, and a **GitHub Actions
self-hosted runner**.

## Why a self-hosted runner, not GitHub's own hosted runners

GitHub's hosted runners live in GitHub's cloud and have no network
path to this machine at all. Running `helm upgrade` against this k3s
cluster from CI therefore needs a runner that's actually on this
machine — but that does **not** mean exposing this machine to the
internet. A self-hosted runner only makes **outbound** HTTPS
connections to GitHub (long-polling for jobs, confirmed against
GitHub's own docs before choosing this design) — no inbound port
needs to be opened or forwarded. Same "outbound-only, nothing exposed"
shape as this project's own proxy/egress discipline elsewhere.

## 1. Install Helm

Helm 4 is current as of 2026-09-20 (verified against Helm's own docs
before writing this — the install script changed from `get-helm-3` to
`get-helm-4` when Helm 4 shipped, and older guides/memory still say
`get-helm-3`, which would silently 404 or fetch a stale major
version):

```bash
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-4
chmod 700 get_helm.sh
./get_helm.sh
helm version   # confirm it actually installed before using it
```

Chart compatibility note, also verified rather than assumed: charts
with `apiVersion: v2` (what `charts/anomaly-detector/` uses) run
unmodified under Helm 4, and `helm upgrade --install` behaves the
same. The one Helm-4-specific change worth knowing about — `--wait`
now requires `watch` RBAC permission, not just `list` — is a non-issue
here, since the runner's kubeconfig is the same full cluster-admin one
the Ansible playbook already wired up (`provisioning/ansible/`).

## 2. Install the self-hosted runner

GitHub generates the exact download URL and a fresh, short-lived
registration token per-repo — copy these from the source rather than
hardcoding a version or token here, since both go stale:

1. On GitHub: `https://github.com/pacificpatel165/netmind-ai` →
   **Settings → Actions → Runners → New self-hosted runner** → choose
   **Linux, x64**.
2. Run the commands that page shows you, inside the `Containerlab`
   distro, in a new directory (e.g. `~/actions-runner`):
   ```bash
   mkdir ~/actions-runner && cd ~/actions-runner
   # the page's own curl/tar commands (exact version + checksum, generated fresh)
   ./config.sh --url https://github.com/pacificpatel165/netmind-ai --token <TOKEN-FROM-THE-PAGE>
   ```
3. Run it as a background service, so it survives closing the
   terminal (same reasoning as `ollama serve` staying up in the
   background — the runner needs to keep polling, not run once):
   ```bash
   sudo ./svc.sh install
   sudo ./svc.sh start
   ```
4. Confirm it's actually connected — GitHub's own Runners page should
   show it **Idle**, not just that the install commands didn't error.

## 3. Confirm the runner can actually do the job

Before relying on CI, check by hand that the account the runner runs
as can already do everything the workflow will ask of it:

```bash
docker version      # Docker CE, already installed (docs/setup/01-...)
kubectl get nodes   # kubeconfig already wired up (provisioning/ansible/)
helm version         # installed above
```

If any of these fail for the runner's own user/environment even
though they work in your normal shell, that's the actual bug to chase
before the first real CI run — not a workflow syntax problem.

## Verifying the whole loop, end to end

Push any real change under `intelligence/anomaly-detection/` (or just
`git commit --allow-empty` to trigger it once for a first test), then
watch it on GitHub's **Actions** tab: tests run, image builds and
pushes to `ghcr.io`, `helm upgrade` runs, rollout status confirms.
Then verify on the cluster itself — see
`charts/anomaly-detector/README.md`'s "Verifying it" section for the
real `kubectl`/`curl`/Prometheus-UI checks.
