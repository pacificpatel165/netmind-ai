# CI/CD + Helm (BACKLOG.md item 44)

Component #5 (anomaly detection) moved off containerlab and onto the
real k3s cluster, deployed by a real CI pipeline instead of a hand-run
`docker build`. Two one-time installs are needed on the `Containerlab`
WSL2 distro before this works: **Helm** itself, and a **GitHub Actions
self-hosted runner**.

See `docs/architecture/ci-helm-flow.html` for a diagram of the full
seven-hop flow this produces — including the two round trips that
aren't obvious from the workflow file alone: the cluster pulling its
own image from `ghcr.io` independently of the runner, and Prometheus
scraping the deployed pod across a completely separate Docker network.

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

**This check passed clean on the first real attempt here, but still
missed a real gap (see fix 3 below) — running these commands by
typing them yourself is not the same environment as the runner's own
`systemd` service.** Both run as the same OS user, but `systemd`
never sources `~/.bashrc`/`~/.profile`, so anything set only there
(like `KUBECONFIG`) is invisible to the service even though it works
perfectly when you type the same command yourself.

## 4. Four real bugs hit on the first live run (all fixed; kept here
so they don't get silently rediscovered)

Every one of these surfaced only once the pipeline actually ran —
none were visible from reading the workflow file. Full blow-by-blow
in `PROGRESS_LOG.md` entry 70; summarized here as the durable
reference.

**Bug 1 — `actions/setup-python@v7` doesn't support this runner at
all.** Failed with `The version '3.12' ... was not found for Debian
12`, regardless of version pinned. Root cause, confirmed live against
the action's own project and a corroborating GitHub Discussion: it
only ships prebuilt Python binaries for GitHub's own hosted-runner
OSes (Ubuntu/Windows/macOS) — self-hosted runners on any other distro
are expected to bring their own Python. **Fix:** the workflow doesn't
call `setup-python` at all — it uses the runner's own system
`python3` (3.11.2, already present) via a venv:
```yaml
- name: Set up venv and install dependencies
  working-directory: intelligence/anomaly-detection
  run: |
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
```

**Bug 2 — `ImagePullBackOff` on deploy.** `helm upgrade` timed out,
`kubectl describe pod` showed the real cause: k3s had no credentials
to pull the image. Root cause: the `ghcr.io` package is deliberately
private (a public package + a self-hosted runner is exactly the
code-execution-from-forked-PRs risk GitHub itself flags). **Fix:**
the chart references an `imagePullSecrets` name
(`charts/anomaly-detector/values.yaml`), and the workflow
creates/refreshes that exact secret every run from the same
`GITHUB_TOKEN` already authenticating the `ghcr.io` push — idempotent
via `--dry-run=client | kubectl apply`, so reruns don't fail
"already exists":
```yaml
- name: Ensure ghcr.io pull secret exists in cluster
  run: |
    kubectl create secret docker-registry ghcr-pull-secret \
      --docker-server=ghcr.io \
      --docker-username=${{ github.actor }} \
      --docker-password=${{ secrets.GITHUB_TOKEN }} \
      --namespace default \
      --dry-run=client -o yaml | kubectl apply -f -
```

**Bug 3 — the fix for bug 2 itself failed:**
`error loading config file "/etc/rancher/k3s/k3s.yaml": permission
denied`. This is the gap step 3's pre-flight check above didn't
catch. Root cause: the interactive shell's `KUBECONFIG=~/.kube/config`
(set in `.bashrc`) never reaches the `systemd`-managed runner service,
which falls back to k3s's raw, root-only kubeconfig file. **Fix:**
the actions-runner has its own `.env` file (a real, required file —
check `~/actions-runner/.env` exists, it's part of the runner's own
required-files list) that the listener loads into every job's
environment, independent of the shell:
```bash
echo "KUBECONFIG=/home/clab/.kube/config" >> ~/actions-runner/.env
sudo ~/actions-runner/svc.sh stop
sudo ~/actions-runner/svc.sh start   # picks up .env on restart, not while already running
```

**Bug 4 — not a runtime failure, a self-caught mistake before
shipping.** This doc originally said `get-helm-3` — stale from memory.
Corrected in section 1 above before the first install, by checking
Helm's own current docs rather than trusting recall.

## Verifying the whole loop, end to end

Push any real change under `intelligence/anomaly-detection/` (or just
`git commit --allow-empty` to trigger it once for a first test), then
watch it on GitHub's **Actions** tab: tests run, image builds and
pushes to `ghcr.io`, `helm upgrade` runs, rollout status confirms.
Then verify on the cluster itself — see
`charts/anomaly-detector/README.md`'s "Verifying it" section for the
real `kubectl`/`curl`/Prometheus-UI checks.
