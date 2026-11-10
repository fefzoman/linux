# Lesson 06 — Linux Package Management: How Software Is Installed and Maintained

> **Goal:** Understand what package managers actually manage, how repositories and dependencies work, why updates differ from upgrades, and how to inspect or troubleshoot software installations safely.
>
> **Format:** One lesson with theory, diagrams, command examples, practical experiments, and an answer key. All experiments marked **Read-only** should be run as a normal user; administrative commands are shown for understanding, not required for practice.

## 1. The big picture: who installs software?

A Linux **package** is a distributable unit of software: it can contain executables, shared libraries, configuration templates, documentation, metadata, and installation/removal instructions. A **package manager** is the system that discovers available packages, chooses compatible versions, installs their files, registers what was installed, upgrades or removes them, and handles dependencies.

A package is **not necessarily an application**. A web server might depend on a package containing a cryptography library; a documentation package might install no executable at all. Likewise, the command `python3` can be supplied by a distribution package whose name differs between distributions.

<img src="images/0601-package_management_layers.png" alt="Package management layers" width="675">

**The main distinction:** `apt`/`dnf` are *high-level* package managers (repositories, version selection, dependency solving). `dpkg`/`rpm` are *package/database tools* (recorded files, installed packages, package format). The latter do not provide the same full repository/dependency workflow by themselves.

**What happens when you request an installation?**

1. The manager reads local repository metadata (possibly refreshing it first).
2. It finds a candidate version compatible with the release and CPU architecture.
3. It solves dependencies, conflicts, replacements, and optional recommendations according to policy.
4. It **shows a transaction plan**: additions, upgrades, removals, and download size.
5. If approved, it downloads packages, validates them under its repository trust configuration, and installs them.
6. Package scripts/triggers may run, and the installed package database is updated.

An installation can change system state beyond copying files; depending on the package, it can add users, update caches, install service units, or start/restart a service.

## 2. What is inside a package?

A typical distribution package includes **payload** (software files) and **metadata** (package name, version, architecture, dependencies, description). Some packages also include **maintainer scripts** or **triggers** executed around installation/removal. Exact packaging differs between `.deb` and `.rpm`.

<img src="images/0602-package_anatomy.png" alt="Anatomy of a package" width="675">

| Field or concept | Why it matters |
|---|---|
| Name | The package identifier used for searching and installation; not always the executable name. |
| Version / release | Identifies a package build, often with distribution-specific patches. |
| Architecture | e.g. `amd64` on Debian/Ubuntu or `x86_64` on Fedora; some packages are architecture-independent. |
| Requires / Depends | Capabilities or packages needed for correct operation. |
| Conflicts / Breaks | Packages or versions that cannot coexist under specified conditions. |
| Recommends / Suggests | Weaker relationships; default handling depends on manager/configuration. |
| File list | Paths the package system records as installed. |
| Scripts / triggers | Actions such as generating caches or updating system integration. |

**Version nuance:** A distribution can backport a security fix without adopting a new upstream version. Do not assume an older-looking version string means the security fix is missing; inspect distribution advisories/changelogs. Version comparison can also include an *epoch* and a distribution release suffix.

### Package formats and families

| Distribution family | High-level manager | Package/database tool | Package format |
|---|---|---|---|
| Debian / Ubuntu | `apt` (`apt-get` for many scripts) | `dpkg`, `dpkg-query` | `.deb` |
| Fedora / RHEL / related | `dnf` (DNF4 or DNF5) | `rpm` | `.rpm` |
| Arch | `pacman` | `pacman` | `.pkg.tar.*` |
| openSUSE | `zypper` | `rpm` | `.rpm` |

**This lesson's hands-on examples focus on Debian/Ubuntu and Fedora/RHEL.** Both `apt` and `dnf` are package managers; one is not a universal command on every Linux system. Do not install a foreign `.deb` or `.rpm` merely because you have the file: ABI, dependency names, distribution versions, and system conventions must match.

## 3. Repositories, indexes, and installed state

A **repository** is a configured source for available software and metadata. It might be a distribution mirror, an internal company repository, or an approved vendor repository. The manager ordinarily chooses from sources intended for the **specific distribution release**.

There are three separate things to keep in mind:

- **Repository:** what a server makes available.
- **Local repository metadata/cache:** the last downloaded description of what is available.
- **Installed package database:** what this machine actually has installed.

<img src="images/0603-metadata_vs_installed.png" alt="Available, cached, and installed state" width="675">

Example: your machine has `tool` version **1.0** installed. A repository publishes **1.1**. Until metadata is refreshed, your package manager might still see 1.0 as the available candidate. Refreshing metadata discovers 1.1; it does **not** install 1.1. Upgrading actually changes the installed state.

| Goal | Debian/Ubuntu | Fedora/RHEL |
|---|---|---|
| Refresh cached metadata | `sudo apt update` | `sudo dnf makecache --refresh` |
| View package info | `apt show bash` | `dnf info bash` |
| Check installed package | `dpkg-query -W bash` | `rpm -q bash` |
| View upgrades | `apt list --upgradable` | `dnf check-upgrade` |

Many `dnf` operations refresh expired metadata automatically; exact caching policies vary. On newer Fedora systems, `dnf` commonly invokes **DNF5**, which differs from DNF4 in some advanced commands and output.

### Where are repository definitions kept?

- **APT:** `/etc/apt/sources.list` and files in `/etc/apt/sources.list.d/`, often with `.sources` (deb822) or legacy `.list` entries. Locally downloaded indexes typically live below `/var/lib/apt/lists/`.
- **DNF:** repository files generally live below `/etc/yum.repos.d/` with `.repo` extension; cache paths depend on DNF version/configuration.
- **Package databases:** Debian uses information under `/var/lib/dpkg/`; RPM uses its RPM database (location varies by release; modern RPM commonly uses `/usr/lib/sysimage/rpm/`).

These are **inspection locations**, not places to edit manually while learning. Use the package manager to alter repository configuration or packages.

## 4. Dependency resolution is a graph problem

A program may need libraries or utilities shipped in other packages. Installation is not always one package → one executable. The solver evaluates the entire set of requirements, installed versions, architecture, and constraints.

<img src="images/0604-dependency_resolution.png" alt="Dependency graph and solver" width="675">

For example, installing hypothetical `app` may need `lib-A` and `lib-B`; `lib-A` may require `lib-C`. The solver has to find a version set that satisfies **all** constraints. Optional recommendations are distinct from hard requirements. A package can also provide a *virtual capability* consumed by other packages, rather than being requested by its concrete name.

Potential outcomes:

- **Dependencies missing:** extra packages are proposed for installation.
- **Incompatible version constraints:** no solution exists under current repositories and policy.
- **Conflicts/replacements:** the proposed transaction may remove or replace a package.
- **Mixed repositories:** a third-party source might offer an unexpectedly preferred version.

**Read the entire proposed transaction**, especially items under *removed*, *replaced*, and *upgraded*. A successful download is not the same as a safe transaction.

### How to inspect dependencies (read-only)

```bash
# Debian / Ubuntu
apt-cache depends bash
apt-cache rdepends bash
apt-cache policy bash

# Fedora / RHEL (DNF version/options can vary)
dnf info bash
rpm -q --requires bash
```

`apt-cache policy` helps explain the installed version, candidate version, and source priorities. RPM requirements can refer to *capabilities* or library symbols, not only human-friendly package names.

## 5. Package trust and software supply chain

Installing from a repository involves trusting more than a download URL. Modern distribution tools verify repository/package data under the configured key and integrity policy. **Cryptographic verification establishes authenticity/integrity according to the trusted keys; it does not establish that the software is harmless.**

<img src="images/0605-repository_trust.png" alt="Repository trust chain" width="675">

- **APT:** distribution repository metadata is authenticated by signatures, and package checksums are tied to that trusted metadata. Configurations commonly restrict each third-party repository to a particular signing key with `Signed-By`.
- **DNF/RPM:** RPM package GPG signature verification and repository metadata verification depend on policy and settings (`gpgcheck`, `repo_gpgcheck`). Do not assume all repositories are equally configured.
- **Third-party repositories:** a trusted repository may provide updates to packages beyond the software you intended. Consider scope, version selection, and whether the vendor is trustworthy.

**Modern APT practice:** Avoid old tutorials that pipe a vendor key into `apt-key add`; use vendor-specific key material with a `Signed-By` repository entry. Do not run `curl ... | sudo bash` as a routine installation method: it hands arbitrary script contents elevated permissions without normal package review.

You can learn what the system trusts without changing it: inspect repository entries and distribution documentation. Do **not** disable signature checks to bypass errors.

## 6. The package lifecycle: installation to removal

<img src="images/0606-package_lifecycle.png" alt="Package lifecycle and transactions" width="675">

| Action | Debian / Ubuntu | Fedora / RHEL | Effect |
|---|---|---|---|
| Refresh indexes | `sudo apt update` | `sudo dnf makecache --refresh` | Refresh available-package metadata only. |
| Install | `sudo apt install PACKAGE` | `sudo dnf install PACKAGE` | Install package and required dependencies. |
| Upgrade | `sudo apt upgrade` | `sudo dnf upgrade` | Apply applicable upgrades under the tool's policy. |
| Remove | `sudo apt remove PACKAGE` | `sudo dnf remove PACKAGE` | Remove package; data/config handling varies. |
| Purge Debian config | `sudo apt purge PACKAGE` | Not a direct 1:1 command | Remove package and package-managed config under Debian rules. |
| Unused dependencies | `sudo apt autoremove` | `sudo dnf autoremove` | Propose removal of now-unneeded dependencies. Review carefully. |

All commands above **change system state** (or refresh privileged caches) and are presented for reference. The practice uses safe inspection and simulation instead.

**`apt upgrade` vs `apt full-upgrade`:** `apt upgrade` may install additional packages as dependencies but does not remove installed packages to complete an upgrade; `apt full-upgrade` can remove packages to resolve the transaction. This matters for kernel/package transitions. Updating the *release* (e.g. from one Ubuntu release to another) is a different procedure from ordinary package upgrades.

### What does removing a package actually remove?

Removing software is not the same as reverting the whole system. After a package is removed, these may remain:

- User-created files (e.g. `$HOME/.config/app/`).
- Service databases, logs, and application state under `/var/lib`, `/var/log` or another path.
- Modified configuration files, depending on package format and removal mode.
- Dependencies that remain necessary to some other package or were explicitly installed.

`apt purge` covers Debian package-managed configuration, not arbitrary user data or every file an application has ever created. **Back up service data before uninstalling** production software.

### Automatic vs manual installations

Package managers track whether some dependencies were installed **automatically** to satisfy another package versus **explicitly/manual** installations. This helps decide which dependencies are unused after a removal.

```bash
# Debian / Ubuntu: read-only
apt-mark showmanual | head
apt-mark showauto | head
```

A package being "automatic" does **not** prove it is safe to remove independently. Always review what the resolver plans.

## 7. Where installed package files go

A system package usually spreads files across the Linux directory hierarchy rather than being placed inside a single application directory. This directly connects Lesson 06 with Lesson 03.

<img src="images/0607-package_file_locations.png" alt="Where package files are installed" width="675">

| Typical path | Purpose |
|---|---|
| `/usr/bin/` | Executable user commands. |
| `/usr/lib/`, `/usr/lib64/` | Libraries or package-related binaries (layout varies). |
| `/usr/share/` | Architecture-independent data and docs. |
| `/etc/` | System-wide configuration. |
| `/var/lib/` | Persistent application or service state. |
| `/var/cache/` | Re-creatable cached data. |
| `/var/log/` | Logs. |
| `/usr/lib/systemd/system/` or `/lib/systemd/system/` | Packaged systemd units (distribution-dependent). |

The file list in a package database reports **tracked** paths; not every runtime-generated file is tracked. On merged-`/usr` systems, `/bin` may point to `/usr/bin`. You may see two path spellings for the same underlying file; that can affect path ownership queries.

### Which package owns a particular file?

```bash
# Debian/Ubuntu — installed-package database
command -v bash
dpkg-query -L bash
dpkg-query -S /usr/bin/bash

# Fedora/RHEL — RPM database
command -v bash
rpm -ql bash
rpm -qf /usr/bin/bash
```

If a command is not installed, `command -v` returns no executable path. If a file exists but belongs to no distribution package, it may have been installed manually, by another package ecosystem, or generated at runtime. `command -v` also finds shell built-ins and aliases in some cases, so it is not by itself proof of a standalone executable file.

## 8. What if two programs have the same command name?

Your shell finds executables according to its `PATH` environment variable (and its own command resolution rules). A system-managed `/usr/bin/python3` can coexist with an application-specific interpreter inside a Python virtual environment.

```bash
printf '%s\n' "$PATH"
type -a python3     # Bash; shows how command names resolve
command -v python3
```

Do **not** infer ownership from the executable name alone. Identify the resolved path first, then determine whether the file belongs to a distribution package. This is particularly important when troubleshooting Python, Node.js, Docker images, and developer tools.

<img src="images/0608-software_install_sources.png" alt="Software ownership ecosystems" width="675">

| Installation method | Typical scope | Usually managed with |
|---|---|---|
| `apt` / `dnf` | OS-wide distribution software | `apt` / `dnf` |
| Python `pip` in a `venv` | A project or virtual environment | `pip` within that `venv` |
| Flatpak / Snap | Sandboxed or app-bundled software | `flatpak` / `snap` |
| Language/runtime manager | A user or project | e.g. `npm`, `cargo`, SDK managers |
| Binary/tarball installed manually | Varies | Manual/vendor procedure |
| Container image | Image filesystem, not generally host packages | Docker/Podman image build/update |

**Avoid running `sudo pip install` into a distribution-managed Python environment.** Prefer isolated virtual environments (`python3 -m venv`), the distribution's own packages, or purpose-built tools such as `pipx` where appropriate. Installing packages into a running container does not update the source image or the host's distribution package database.

## 9. Troubleshooting package management

<img src="images/0609-package_troubleshooting.png" alt="Troubleshooting decision tree" width="675">

| Symptom | First questions and safe checks | Common causes |
|---|---|---|
| `command not found` | `command -v NAME`; inspect `$PATH` | Not installed, different command name, path not in `PATH`. |
| `Unable to locate package` | Check distro/release, repository configuration, indexes, spelling | Wrong package name, disabled/unavailable repo, stale metadata. |
| `No match for argument` (DNF) | `dnf search NAME`; `dnf repolist` | Different name or repository availability. |
| Dependency conflict | Read **full** proposed transaction and package versions | Mixed releases/repos, incompatible constraints, held versions. |
| Signature / GPG error | Check configured source and its trusted key | Expired/rotated key, wrong source, tampering or bad metadata. |
| Lock / another package process | Identify the responsible process; check logs | Concurrent update process or package daemon. |
| Disk space exhausted | `df -h`; `df -i` | Full filesystem or inode exhaustion. |
| Package installed, command missing | Inspect package file list and `PATH` | Library-only package, command renamed, wrong environment. |

Never fix a problem by immediately deleting package locks, removing package databases, or disabling signature verification. First determine the active operation and the underlying cause. For production systems, also check service restart implications and rollback/backup options.

### Package history and reproducibility

```bash
# Debian/Ubuntu — logs may rotate or be absent
ls /var/log/apt/history.log*

# Fedora/RHEL — show recorded package transactions
dnf history list
```

For repeatable installations, record the **distribution release, repository set, package versions, and architecture**. Version constraints and repository snapshots matter in reproducible servers and container builds. Package managers do not all provide a general-purpose, reliable one-command rollback; package transaction history is not a substitute for system snapshots/backups.

---

## 10. Guided practice — observe first, don't change the OS

**Safety rule:** Run as an unprivileged user. These exercises only query local state or repository metadata, except the optional **simulation** commands. They do not install or remove packages. A metadata query can sometimes contact repositories. Use the branch matching your OS; in minimal containers, some commands or manuals may be missing.

### Exercise 1 — Identify the distribution and its manager

```bash
cat /etc/os-release
command -v apt dnf dpkg-query rpm
```

**Think:** What are `ID`, `VERSION_ID`, and `ID_LIKE`? Which tools are present? Why isn't the package manager necessarily universal across Linux systems?

### Exercise 2 — Distinguish availability from installation

```bash
# Debian / Ubuntu
apt search bash
apt show bash
apt list --installed bash

# Fedora / RHEL
dnf search bash
dnf info bash
rpm -q bash
```

**Record:** Available version(s), installed version, package description, and source/repository information if displayed. Does a search match prove a package is installed?

### Exercise 3 — Discover the binary-to-package mapping

```bash
command -v bash

# Debian / Ubuntu
dpkg-query -L bash | head -30
dpkg-query -S /usr/bin/bash

# Fedora / RHEL
rpm -ql bash | head -30
rpm -qf /usr/bin/bash
```

If `/usr/bin/bash` is not the database-recorded path on your system, choose an existing **exact pathname from the package file list**. Find a binary, a documentation file, and—if supplied—a configuration file. What does the package own versus create later?

### Exercise 4 — See the candidate version and dependency constraints

```bash
# Debian / Ubuntu
apt-cache policy bash
apt-cache depends bash

# Fedora / RHEL
dnf info bash
rpm -q --requires bash | head -30
```

**Think:** Why can the candidate version differ from the installed version? Why might the requirement output contain symbols or library capabilities instead of package names?

### Exercise 5 — Inspect repository definitions (no edits)

```bash
# Debian / Ubuntu
ls -l /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null

# Fedora / RHEL
dnf repolist
ls -l /etc/yum.repos.d/ 2>/dev/null
```

Choose the branch for your machine. Some files are absent by design. Which distribution release or vendor does each configured repository target? **Do not change repositories.**

### Exercise 6 — Read the package database versus the filesystem

```bash
# Debian / Ubuntu
dpkg-query -W -f='${binary:Package} ${Version}\n' bash

# Fedora / RHEL
rpm -q --qf '%{NAME} %{VERSION}-%{RELEASE} %{ARCH}\n' bash

ls -l /usr/bin/bash
```

**Think:** What does the package database record? What does `ls` inspect? Why can two paths to a binary appear after `/usr` merging?

### Exercise 7 — Simulate a change (APT) or plan it on paper

```bash
# Debian / Ubuntu: dry run; never adds/removes packages
apt-get -s install bash
apt-get -s upgrade
```

On Fedora/RHEL, write out the install/upgrade commands and describe what you would review in the transaction. Simulations are helpful but **not a guarantee** of the exact future transaction; repository state and machine state may change before execution.

**Think:** Would you approve a transaction that unexpectedly removes many packages? What would you investigate first?

### Exercise 8 — Find installation history

```bash
# Debian / Ubuntu
ls -l /var/log/apt/history.log* 2>/dev/null

# Fedora / RHEL
dnf history list
```

**Think:** Does your system retain historical logs? Why might a container have little or no package-manager history?

### Exercise 9 — Inspect software installed another way

```bash
printf 'PATH=%s\n' "$PATH"
command -v python3
command -v pip3
command -v flatpak
command -v snap
```

Missing commands are normal. For one existing path, explain which tool is most likely responsible for its lifecycle. A command path alone does not always establish its origin.

### Exercise 10 — Solve three production scenarios (no destructive commands)

1. `apt update` reports a signature problem in an unfamiliar repository. Should you disable verification or identify the repository/key?
2. A Python dependency was installed in a `venv`, but the system `python3` cannot import it. Why?
3. Removing a database-server package leaves data under `/var/lib`. Is that necessarily a bug? What would you protect before cleanup?

### Exercise 11 — Check your machine's storage before a transaction

```bash
df -h /
df -i /
```

**Think:** What's the difference between byte exhaustion and inode exhaustion? Why might either make a transaction fail?

### Exercise 12 — Create your own package-management cheat sheet

Fill in one row for your distribution: find a package, display its dependencies, find the package owning an executable, preview a transaction, upgrade, and remove. Which commands are read-only? Which need privileges? **Do not run the change commands** during this exercise.

---

## 11. Self-check and answer key

<details>
<summary><strong>Expand after completing the exercises</strong></summary>

1. **Package vs application:** A package is an installable unit; it can contain libraries, binaries, or data without being a standalone app.
2. **Repository vs database:** Repositories advertise available builds; the installed package database describes the local machine; a local cache stores downloaded repository metadata.
3. **Refresh vs upgrade:** Refreshing indexes changes what versions the manager knows about. Upgrading changes installed packages.
4. **Dependency solver:** It resolves a whole compatible set, not just one archive. A conflict may require a different version or a changed transaction.
5. **Ownership query:** `dpkg-query -S` and `rpm -qf` query recorded file ownership; manually installed and runtime-generated files may not be owned by a distribution package.
6. **Signature validation:** It checks authenticity/integrity against configured trust, not software safety or correctness.
7. **Removal:** Package-managed files can be removed while personal files, database state, or unrelated application data remain.
8. **PATH vs package name:** An executable's resolution depends on environment and shell rules. A command name may differ from its package name.
9. **Admin operations:** Install/upgrade/remove normally need root privileges; inspection ordinarily does not.
10. **Version reproducibility:** Distribution release, repository set, candidate versions, architecture, and package selection influence the result.
11. **Production troubleshooting:** Never blindly delete locks or bypass GPG checks; identify source, state, and transaction effects first.
12. **Why logs may be missing:** Minimal images may not have all managers/logs; logs rotate and some installations use different tooling.

</details>

## 12. Command reference

| Task | Debian / Ubuntu | Fedora / RHEL |
|---|---|---|
| Search | `apt search TERM` | `dnf search TERM` |
| Display package info | `apt show PACKAGE` | `dnf info PACKAGE` |
| Check installed package | `dpkg-query -W PACKAGE` | `rpm -q PACKAGE` |
| List installed package files | `dpkg-query -L PACKAGE` | `rpm -ql PACKAGE` |
| Find owner of installed path | `dpkg-query -S PATH` | `rpm -qf PATH` |
| Show requirements | `apt-cache depends PACKAGE` | `rpm -q --requires PACKAGE` |
| View candidate/source | `apt-cache policy PACKAGE` | `dnf info PACKAGE` |
| List repositories | Inspect `/etc/apt/sources.list.d/` | `dnf repolist` |
| Simulate install | `apt-get -s install PACKAGE` | Review DNF plan; specific dry-run options vary |
| Refresh package metadata | `sudo apt update` | `sudo dnf makecache --refresh` |
| Install | `sudo apt install PACKAGE` | `sudo dnf install PACKAGE` |
| Upgrade packages | `sudo apt upgrade` | `sudo dnf upgrade` |
| Remove | `sudo apt remove PACKAGE` | `sudo dnf remove PACKAGE` |
| Review transaction history | `/var/log/apt/history.log*` | `dnf history list` |

**Important:** Read-only commands may still use the network; commands marked `sudo` change system state or privileged caches. In automation, Debian-family scripts often use `apt-get` rather than interactive `apt` because CLI presentation behavior differs.

## 13. What you should be able to explain

After this lesson, you should be able to answer: **Where did this binary come from? Which package owns it? Which repository supplied it? What dependencies and version constraints exist? What exactly will change if I install, upgrade, or remove it?**

The skill is not memorizing command flags: it is being able to **reconstruct the chain from repository → candidate package → dependency transaction → installed files → running software**, and then troubleshoot the chain safely.

### Further reading (official documentation)

- [Debian Reference — Package management](https://www.debian.org/doc/manuals/debian-reference/ch02.html)
- [Ubuntu Server — Third-party repository security](https://ubuntu.com/server/docs/explanation/software/third-party-repository-usage/)
- [DNF5 — Command documentation](https://dnf5.readthedocs.io/en/stable/dnf5.8.html)

**Next logical lesson:** services and `systemd` — how installed service packages become running daemons, how units work, and how service logs are inspected with `journalctl`.
