# AWS networking setup (LocalStack + Terraform)

Step-by-step "how" per this folder's convention. Not one of NetMind's
11 components — a separate exercise (`BACKLOG.md` item 29) closing the
public-cloud-networking resume gap, run against LocalStack instead of
a real AWS account. For the *why* — scope, why Terraform, why this
VPC layout — see `cloud/aws-networking/README.md` and `PROGRESS_LOG.md`
entries dated 2026-09-18 (56, 57).

Prerequisite: Docker CE installed and running (component #1's own
prerequisite — see `01-network-lab-environment.md` §3). Runs inside
the same `Containerlab` WSL2 distro as everything else; no separate
environment needed.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Docker CE installed and running | `docker version` | See `01-network-lab-environment.md` §3 |

---

## 0. Fix `PATH` first, once, before installing anything

```bash
grep -q '.local/bin' ~/.bashrc || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
grep -q '.local/bin' ~/.profile 2>/dev/null || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.profile
grep local/bin ~/.bashrc ~/.profile   # confirm both actually have it
```

Open a genuinely new terminal (not just re-run a command) before
continuing — see Troubleshooting if skipped.

## 1. Install LocalStack, Terraform, and `awslocal`

```bash
pip install localstack awscli awscli-local --break-system-packages
```

Sign up free at `https://app.localstack.cloud`, grab the auth token,
then:

```bash
localstack auth set-token <your-token-here>
```

## 2. Start LocalStack

```bash
localstack start -d
localstack status services   # wait until ec2 shows "available"
```

## 3. Install Terraform

```bash
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
CODENAME=$(. /etc/os-release && echo "$VERSION_CODENAME")
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com ${CODENAME} main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install -y terraform
terraform -version
```

## 4. Run it

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/cloud/aws-networking
terraform init
terraform plan
terraform apply -auto-approve
```

## 5. Verify

```bash
awslocal ec2 describe-vpcs --query 'Vpcs[*].{Id:VpcId,CIDR:CidrBlock,Tag:Tags[0].Value}'
awslocal ec2 describe-subnets --query 'Subnets[*].{Id:SubnetId,CIDR:CidrBlock,AZ:AvailabilityZone,Public:MapPublicIpOnLaunch}'
awslocal ec2 describe-route-tables --query 'RouteTables[*].{Id:RouteTableId,Routes:Routes}'
awslocal ec2 describe-security-groups --query 'SecurityGroups[*].{Id:GroupId,Name:GroupName,Ingress:IpPermissions}'
```

Expected: one VPC (`10.60.0.0/16`) alongside LocalStack's own
pre-populated default VPC (`172.31.0.0/16` — not something this
exercise creates), two subnets (`10.60.1.0/24` public, `10.60.2.0/24`
private), the public subnet's route table showing a
`0.0.0.0/0 -> igw-...` route and the private subnet's route table
showing only the local VPC route (no default route — deliberate, see
Troubleshooting), and `db-sg` showing an ingress rule whose source is
`web-sg`'s group ID rather than a CIDR. That's the exit criterion —
independently confirmed against the LocalStack API, not just trusting
`terraform apply`'s own output. Full design detail:
`cloud/aws-networking/README.md`.

## 6. Tearing down

```bash
terraform destroy -auto-approve
localstack stop
```

---

## Troubleshooting notes

- **`localstack`/`awslocal`: command not found, right after installing
  them.** `pip install --break-system-packages` on this distro installs
  to `~/.local/bin`, which isn't on `PATH` by default — `.bashrc` alone
  doesn't reliably cover every way a terminal gets opened here. Run §0
  above, covering both `.bashrc` and `.profile`, then open a genuinely
  new terminal (re-running a command in the same shell won't pick up
  the change).
- **`localstack start` fails or refuses to start, even with a valid
  install.** LocalStack merged Community and Pro into one image in
  2026 and now requires a free account + auth token to start at all,
  even for personal/non-commercial use — the old
  `LOCALSTACK_ACKNOWLEDGE_ACCOUNT_REQUIREMENT=1` bypass expired
  2026-04-06. Sign up at `https://app.localstack.cloud` and run
  `localstack auth set-token <token>` (§1) before starting.
- **`apt update` fails: `Malformed entry 1 (Component)` on the
  HashiCorp source list.** The `Containerlab` distro doesn't have
  `lsb_release` installed (minimal WSL2 image) — a `$(lsb_release -cs)`
  substitution silently expands to nothing, producing a malformed
  `.list` file. §3 above already reads `/etc/os-release` directly
  instead, which works on any Debian/Ubuntu system. If retrying after
  hitting this, clear the corrupted files first (`gpg --dearmor`
  refuses to overwrite non-interactively):
  ```bash
  sudo rm -f /usr/share/keyrings/hashicorp-archive-keyring.gpg /etc/apt/sources.list.d/hashicorp.list
  ```
- **`awslocal: command not found`, even though `localstack` itself
  works.** `awslocal` ships in a separate package (`awscli-local`), not
  bundled with the `localstack` pip package. Install with
  `pip install awscli awscli-local --break-system-packages` (§1) and
  confirm `~/.local/bin` is on `PATH` (§0).
- **Private subnet has no outbound route — is that a bug?** No —
  NAT Gateways are a Pro-only LocalStack feature, deliberately not
  provisioned here. The private subnet is genuinely unreachable
  outbound, same as a real private subnet with no NAT attached. If a
  future exercise needs outbound-from-private, that's the point where
  LocalStack Pro or a real AWS account becomes necessary.
