# Lesson 09 — Linux Boot, Services, and Logs

> **Goal:** Understand how a powered-off machine reaches a usable Linux system, how its long-running services are started and supervised, and how to investigate problems using systemd and logs. **Prerequisites:** processes, users/permissions, directory hierarchy, shell basics. **Environment:** examples target a typical systemd-based Linux host (Ubuntu, Debian, Fedora, RHEL). Core exercises are read-only and require no `sudo`.

## 1. Mental model: three connected systems

A Linux server is not simply “on” or “off.” Its **boot path** brings up the operating system, its **service manager** activates and supervises workloads, and its **logging system** provides evidence about what happened. These components are connected but not identical:

| Question | Main component | Example |
| --- | --- | --- |
| How did the kernel start? | Firmware, bootloader, kernel, initramfs | Bootloader loads a kernel image |
| Who starts the SSH daemon? | Init/service manager (often systemd, PID 1) | `ssh.service` or `sshd.service` |
| Will the daemon start on a future boot? | Unit enablement and dependencies | `systemctl is-enabled …` |
| Why did it fail at 08:15? | Unit state, process exit status, journal | `journalctl -u … --since …` |
| Does the application actually work? | Application-level check | HTTP health endpoint, connection test |

**Fundamental distinction:** a service can be **enabled but stopped**, **running but disabled**, or **running but unhealthy**. These describe different properties.

<img src="images/0901-system_overview.png" alt="End-to-end boot, services and logging overview" width="675">

## 2. Complete boot sequence: power button to login

The common sequence on a conventional machine is:

1. **Firmware (UEFI or legacy BIOS)** initializes enough hardware to locate and launch the next boot component. UEFI can load an EFI executable from the EFI System Partition (ESP); legacy BIOS uses a different path.
2. **Boot manager/bootloader**, often GRUB or systemd-boot, selects a boot entry and loads the **kernel** and commonly an **initramfs**. Some UEFI systems boot a kernel or unified kernel image directly without a separate conventional bootloader.
3. **Linux kernel** starts, initializes CPU/memory management, sets up drivers and early kernel subsystems, and prepares the initial userspace environment. Its boot arguments come from the kernel command line.
4. **initramfs (initial RAM filesystem)** runs early userspace tools/scripts when needed. It may discover storage, load needed modules, assemble RAID/LVM, unlock an encrypted volume, or connect to network-based root storage.
5. **Switch to the real root filesystem:** early userspace mounts the intended root and transitions to it, typically using `switch_root` or an equivalent handoff. The precise implementation differs.
6. **Init process (PID 1)** starts (commonly systemd). It activates units according to dependencies and configured targets, initializes system facilities, and starts login services and applications.
7. **Usable system:** console/network login becomes available; services may continue initializing after the first prompt appears.

<img src="images/0902-boot_sequence.png" alt="Linux boot sequence" width="675">

### What is loaded from where?

| Object | Typical location / nature | Purpose |
| --- | --- | --- |
| UEFI firmware | Motherboard firmware | Starts a bootable EFI image |
| ESP | FAT-formatted system partition, often mounted at `/boot/efi` or `/efi` | Holds EFI boot applications |
| Kernel image | Often under `/boot`; may be inside a unified kernel image | OS core |
| initramfs image | Often under `/boot`; sometimes embedded | Temporary early userspace |
| Root filesystem | Local partition, LVM, encrypted volume, network, etc. | Actual `/` directory tree |
| PID 1 | Started by the kernel / initramfs handoff | Initializes and manages userspace |

**Why initramfs exists:** the root filesystem may require drivers, keys, or storage setup that cannot be assumed ready at the earliest boot stage. A small temporary userspace solves those prerequisites before the final root is mounted. Not every setup needs a separate initramfs.

<img src="images/0903-initramfs_root.png" alt="From initramfs to the real root filesystem" width="675">

**Safe observations:**

```bash
uname -r                     # Kernel release currently running
cat /proc/cmdline            # Boot parameters passed to kernel
ps -p 1 -o pid,ppid,comm,args
findmnt -T /                # Filesystem backing the root path
ls -la /boot                # Inspect if present and readable
```

Do not assume `/boot` and the ESP are identical, or that the filenames/layout are the same on every distro.

## 3. PID 1 and the process tree

The **init** process is special because it is the ancestor or adoptive parent of many userspace processes; it also has responsibilities for reaping terminated children and coordinating system shutdown. On many modern distributions PID 1 is **systemd**, but there are alternatives (OpenRC, runit, SysV-style init). In a container, PID 1 might be an application, wrapper, or minimal init. The container normally **shares the host kernel** and does not run firmware/bootloader initialization.

```bash
ps -p 1 -o pid,ppid,stat,comm,args
cat /proc/1/comm
pstree -p 1                 # If pstree is installed
```

Be careful: `systemctl` being present on disk does **not** prove that the current environment has a working systemd system manager. If PID 1 is not systemd, the system-level exercises below may not apply. A `systemctl` connection error in a container is frequently an **environment mismatch**, not evidence that systemd itself is broken.

<img src="images/0904-pid1_processes.png" alt="PID 1 supervises the system" width="675">

## 4. Service, daemon, unit, and target

A **daemon** is usually a background process offering a function (such as SSH, DNS, or HTTP). A **service** is a managed function that can be backed by one process, multiple processes, or even a short-lived action. A **systemd unit** is systemd's configuration/management object; not all units are services.

| Unit suffix | Role | Example (names vary) |
| --- | --- | --- |
| `.service` | Manage a process or one-time task | `sshd.service` |
| `.socket` | Listen for connections; optionally activate a service | `systemd-journald.socket` |
| `.timer` | Schedule activation of a unit | `logrotate.timer` |
| `.target` | Group/synchronize other units | `multi-user.target` |
| `.mount` | Manage a mount point | `home.mount` |
| `.automount` | Mount on first access | `home.automount` |
| `.path` | Trigger on filesystem events | `example.path` |
| `.slice` | Group processes for resource management | `system.slice` |
| `.scope` | Manage a set of externally created processes | `session-2.scope` |

A **target** is not a single application. Think of it as an activation/synchronization point with dependencies. Typical default targets are `multi-user.target` (server/console) or `graphical.target` (graphical environment). Target activation does not guarantee that every application is responding correctly.

```bash
systemctl get-default
systemctl list-units --type=target --state=active --no-pager
systemctl list-unit-files --type=service --no-pager
systemctl list-units --type=service --state=running --no-pager
```

The first service listing describes **unit files and enablement**; the second describes **loaded, running units right now**. They are not interchangeable.

## 5. How systemd decides what starts: dependencies vs ordering

systemd uses a dependency graph rather than simply executing a flat startup script from top to bottom. Independent units can often start in parallel.

| Directive | Effect | Important detail |
| --- | --- | --- |
| `Wants=other.service` | Pulls in the other unit (weak dependency) | A failure of `other` does not automatically fail this unit's start transaction |
| `Requires=other.service` | Stronger requirement dependency | Combine with ordering where you need its successful startup before yours |
| `After=other.service` | Defines startup ordering if both are started | **Does not** itself start `other` |
| `Before=other.service` | Opposite ordering direction | **Does not** itself pull in `other` |
| `Conflicts=other.service` | Units should not run together | Stop/start ordering may also be needed |
| `WantedBy=multi-user.target` | Installation metadata for `enable` | Not a runtime instruction in itself |

**Example:**

```ini
[Unit]
Description=Example API
Wants=network-online.target
After=network-online.target
```

This requests the online-network synchronization unit and orders the API after it. Whether you should use `network-online.target` depends on the application's needs and whether the distribution has a working “wait online” implementation. Most network-aware services should tolerate connectivity changes rather than assuming the network can never disappear.

**Key distinction:** *activation* (`Wants=`/`Requires=`) and *ordering* (`After=`/`Before=`) are separate. A startup order alone is not a dependency request.

<img src="images/0905-dependencies.png" alt="Ordering and dependency relationships" width="675">

Use these inspection commands:

```bash
systemctl list-dependencies --reverse some-unit.service --no-pager
systemctl show some-unit.service -p Wants -p Requires -p After
systemctl list-dependencies multi-user.target --no-pager
```

Some relationships are generated or implicit. A dependency display is a useful view, not necessarily every nuance of the full graph.

## 6. Understand a real `.service` file

systemd unit files use INI-style sections. Here is an **illustrative** unit (do not copy it to a running host without creating its user, code, and directories):

```ini
# /etc/systemd/system/example-worker.service
[Unit]
Description=Example background worker
After=network.target

[Service]
Type=exec
User=example-worker
WorkingDirectory=/opt/example-worker
ExecStart=/usr/bin/python3 /opt/example-worker/worker.py
Restart=on-failure
RestartSec=5s
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

- `[Unit]` describes the unit and relationships.
- `[Service]` defines how systemd starts the process, its credentials, and restart behavior.
- `[Install]` defines how commands such as `systemctl enable` install activation symlinks.
- `ExecStart=` is an executable plus arguments; it is **not normally evaluated by a shell**. Shell operators like `|`, `>`, `&&`, and `$()` need an explicit shell invocation when necessary (and should often be avoided in service definitions).
- `User=` supplies the OS identity for the process; paths and permissions must work for that user.
- `Restart=on-failure` restarts after qualifying failures, but **rate limiting** can stop repeated attempts.

### Service types and readiness

| `Type=` | What systemd treats as startup completion | Typical usage |
| --- | --- | --- |
| `simple` | Starts process without waiting for application initialization | Basic long-lived program |
| `exec` | Waits until the executable was successfully invoked | Useful for catching setup/exec errors |
| `notify` | Waits for a readiness notification from the service | App explicitly supports `sd_notify`/equivalent |
| `forking` | Expects traditional process-backgrounding | Legacy daemons |
| `oneshot` | Waits for the command(s) to finish | One-time initialization |

**Not the same as application health:** `active (running)` only means the service manager believes the process/service is active. An HTTP server may still be failing requests. A `Type=oneshot` service can finish successfully and become `inactive (dead)`; with `RemainAfterExit=yes`, it can instead remain `active (exited)`.

<img src="images/0906-service_lifecycle.png" alt="Service states and restart policy" width="675">

### Where unit files come from

| Location | Typical role |
| --- | --- |
| `/usr/lib/systemd/system/` (or `/lib/systemd/system/`) | Distribution/vendor-provided definitions |
| `/etc/systemd/system/` | Administrator overrides/custom system units |
| `/run/systemd/system/` | Runtime definitions/overrides |
| `~/.config/systemd/user/` | Per-user units |

Effective configuration may combine a base unit and **drop-in** files. Inspect what is really loaded:

```bash
systemctl cat some-unit.service
systemctl show some-unit.service -p FragmentPath -p DropInPaths -p ExecStart
```

For managed changes, a common admin approach is `sudo systemctl edit UNIT`, producing a drop-in rather than modifying vendor files. After changing unit definitions, run `systemctl daemon-reload`; this **reloads systemd's configuration**, not the application's internal config.

## 7. Active, enabled, failed, static, masked: different dimensions

Three questions must be kept separate:

1. **Loaded** — can systemd load configuration for this unit?
2. **Active state** — what is happening *now* (`active`, `inactive`, `failed`, `activating`, `deactivating`)?
3. **Enablement** — is the unit linked into an activation scheme (`enabled`, `disabled`, `static`, `masked`, etc.)?

| Situation | Meaning |
| --- | --- |
| Enabled + inactive | Configured for activation, not currently active |
| Disabled + active | Started manually, by dependency, socket, or another mechanism |
| Static + active | No direct `[Install]` enablement; can still be activated |
| Masked | Unit activation is deliberately blocked |
| Failed | Last operation or process failure placed unit in failure state |
| Active (exited) | A completed one-time action remains considered active, depending on unit configuration |

```bash
unit='some-unit.service'      # Replace with real unit name
systemctl status "$unit" --no-pager
systemctl is-active "$unit"  # Printed state matters; nonzero can be normal
systemctl is-enabled "$unit" # 'static' and other values need interpretation
systemctl show "$unit" -p LoadState -p ActiveState -p SubState -p UnitFileState -p MainPID -p Result
```

Be careful when relying only on exit codes: `is-enabled` can return success for certain non-`enabled` states (including `static`) depending on state/version. Examine the text.

## 8. `start`, `enable`, `reload`, `restart`, `daemon-reload`

| Command | Immediate effect | Persists as boot configuration? |
| --- | --- | --- |
| `systemctl start UNIT` | Attempts to activate now | No |
| `systemctl stop UNIT` | Attempts to stop now | No |
| `systemctl restart UNIT` | Stops and starts again | No |
| `systemctl reload UNIT` | Requests application config reload if supported | No |
| `systemctl enable UNIT` | Installs activation symlinks | Yes, as configured |
| `systemctl disable UNIT` | Removes those enablement symlinks | Yes |
| `systemctl enable --now UNIT` | Enable **and** start now | Yes |
| `systemctl mask UNIT` | Blocks unit activation | Yes until unmasked (runtime masking also exists) |
| `systemctl daemon-reload` | Reparse unit definitions and rebuild dependencies | Not an application restart |

All these **mutating** commands can affect workloads; most system-wide invocations require administrative rights. **Do not run them as part of the read-only labs.** `reload` is application-specific and may not be supported; `restart` generally introduces a service interruption.

## 9. Socket activation, timers, and how they differ from `cron`

A `.socket` unit can open/listen on a Unix or network socket and activate its matching service on demand. This can delay service startup until actually needed and can let the service inherit an already-open listening socket. Applications must support the activation method.

A `.timer` schedules another unit, often a `.service`. It supports calendar expressions and monotonic intervals. Its trigger timing is not identical to a service actually finishing. `cron` is another scheduler, with different configuration and supervision behavior.

```bash
systemctl list-timers --all --no-pager
systemctl list-sockets --all --no-pager
# On systems with systemd user manager:
systemctl --user list-timers --all --no-pager
```

<img src="images/0907-activation.png" alt="Socket activation and timer triggering" width="675">

## 10. Linux logging architecture

Linux does not have just one universal `system.log` file. Several producers, collectors, and storage paths coexist:

- **Kernel:** messages from drivers, storage, hardware, networking and other kernel components. Kernel ring buffer is one source; access to `dmesg` may be restricted.
- **Processes/services:** application output to stdout/stderr, syslog APIs, application-managed log files, or remote logging.
- **systemd-journald:** ingests messages and stores records with metadata, commonly available via `journalctl`.
- **rsyslog/syslog-ng (optional):** can copy/route events to text files such as `/var/log/syslog` or `/var/log/messages`, or to remote destinations.
- **Application logs:** web-server access logs, databases' own logs, and application-specific files may use different paths and retention.

<img src="images/0908-logging_architecture.png" alt="Messages flow into the journal and other log destinations" width="675">

### Why the journal is more than text

A journal entry can include structured fields:

| Field | Description |
| --- | --- |
| `MESSAGE` | Human-readable event |
| `_SYSTEMD_UNIT` | Unit associated with a trusted process context, when available |
| `_PID`, `_UID` | Process and user metadata |
| `_BOOT_ID` | Identifies the boot session |
| `PRIORITY` | Severity, commonly 0 (emergency) through 7 (debug) |
| `__REALTIME_TIMESTAMP` | Recorded real-time timestamp |

The journal can be richer than a plain text log. **Do not assume messages are truthful** merely because they have trusted metadata: an application can log arbitrary text.

## 11. `journalctl`: ask narrow, reproducible questions

Use `--no-pager` in scripts and copied examples to avoid opening a pager. The shell's quoting rules still apply.

| Goal | Example |
| --- | --- |
| Latest 30 accessible messages | `journalctl -n 30 --no-pager` |
| Current boot | `journalctl -b --no-pager` |
| Previous retained boot | `journalctl -b -1 --no-pager` |
| List retained boot IDs | `journalctl --list-boots --no-pager` |
| One unit, current boot | `journalctl -b -u ssh.service --no-pager` |
| Recent logs for a unit | `journalctl -u UNIT -n 50 --no-pager` |
| Errors and above | `journalctl -p err -b --no-pager` |
| Kernel messages | `journalctl -k -b --no-pager` |
| Since specific time | `journalctl --since '2026-10-20 08:00:00' --no-pager` |
| Time range | `journalctl --since 'today 08:00' --until 'today 08:30' --no-pager` |
| More precise timestamps | `journalctl -o short-iso-precise -n 20 --no-pager` |
| Show record fields | `journalctl -o verbose -n 1 --no-pager` |
| Follow new lines | `journalctl -f -u UNIT` (Ctrl+C to stop) |

`UNIT` must be replaced by an actual name. `journalctl -u` includes entries associated with a unit; not every event emitted by an application necessarily has the expected unit attribution. For multi-service incidents, do not filter so narrowly that you miss prerequisite failures.

**Reading a log line:** identify (1) timestamp and time zone, (2) boot, (3) service/PID, (4) severity, (5) message, (6) what happened immediately before. An error following a failure is not always the *root cause*.

<img src="images/0909-journal_query.png" alt="Structured journal entry and common filters" width="675">

### Logging priority vs failure state

A journal severity `err` is a classification of a **message**; a systemd `failed` state is a classification of a **unit**. One does not guarantee the other. A service might log errors while staying active, or die with sparse logs.

## 12. Journal persistence, access, rotation, and security

Common storage patterns:

- `/run/log/journal/` — **volatile** journal on runtime storage, commonly lost across reboot.
- `/var/log/journal/` — **persistent** journal when configured/available.
- journald's behavior depends on configuration such as `Storage=`, the system layout, and runtime conditions; avoid inferring retention from one directory alone.

```bash
journalctl --disk-usage
journalctl --list-boots --no-pager
ls -ld /run/log/journal /var/log/journal 2>/dev/null
```

Old logs can disappear because they were never stored persistently, due to retention limits, disk pressure, access restrictions, or rotation. Some distributions provide extra permissions for journal-reading groups. **Do not loosen journal permissions solely for learning**; logs may contain usernames, paths, tokens, and other sensitive information. Retention/cleanup (`journalctl --vacuum-*`), journald configuration changes, and daemon restarts are administrator operations, not part of this lesson's labs.

Compare this with conventional text files:

```bash
ls -la /var/log
# Only run if a file exists and is readable:
tail -n 30 /var/log/syslog
# Or, on some distributions:
tail -n 30 /var/log/messages
```

A system can use the journal *without* creating either `syslog` or `messages` text files.

## 13. Diagnosing boot delays and failed services

Start from **symptom → stage → evidence** rather than guessing commands.

| Symptom | First investigation | Likely areas |
| --- | --- | --- |
| Machine never reaches bootloader | Firmware/console/UEFI state | Hardware or boot entry |
| Kernel cannot find root FS | Console output, kernel cmdline, initramfs | Disk, UUID, drivers, encryption |
| Login appears late | `systemd-analyze time`, `critical-chain` | Boot dependencies and slow units |
| Service `failed` | `systemctl status UNIT`, journal | Exit code, bad config, permission, missing dependency |
| Service is running, port closed | `ss -ltnp`, app logs, bind address | App startup, listen config, firewall |
| Service starts, then repeatedly dies | `systemctl show` and journal | Crash/restart loop, OOM, rate limiting |
| No previous boot logs | `journalctl --list-boots` | Volatile journal, access, retention |

Commands to examine startup on a systemd **host**:

```bash
systemd-analyze time
systemd-analyze blame | head -n 20
systemd-analyze critical-chain
systemctl --failed --no-pager
```

`blame` shows per-unit startup durations, but **the longest individual unit is not necessarily the cause of the longest boot delay**: dependencies, parallelism, and waiting all matter. `critical-chain` shows one timing/order view, not a complete performance profile.

### A disciplined service investigation

1. **Identify** the exact unit: `systemctl list-units --type=service --all`.
2. **Inspect** state and result: `systemctl status UNIT` and `systemctl show UNIT -p Result -p ExecMainStatus -p MainPID -p NRestarts` (property availability may vary).
3. **Read** current-boot and time-bounded logs: `journalctl -b -u UNIT --since '...'`.
4. **Inspect** the effective definition: `systemctl cat UNIT`; verify `ExecStart`, `User`, `WorkingDirectory`, environment, permissions.
5. **Examine dependencies**: `systemctl list-dependencies UNIT` and any corresponding prerequisite's logs.
6. **Check externally**: endpoint connectivity, `ss`, disk space, permissions, application-specific health.
7. **Change only after diagnosis**; preserve evidence before restarting, as restarts can hide timing/race problems.

<img src="images/0910-troubleshooting.png" alt="A practical troubleshooting decision tree" width="675">

**Illustrative scenario:** a web API reports `active (running)` but clients get connection refused. Instead of repeatedly restarting it, verify its listening socket (`ss -ltn`), bind address, port, firewall, and application logs. Process existence is not equivalent to service readiness.

## 14. Practical labs — read-only by default

**Environment:** Bash on a Linux machine, preferably systemd as PID 1. Run commands as an ordinary user. If systemd is unavailable (common in containers/WSL environments), complete Labs 1–2, 10, and 13–14, and use the command examples conceptually for the others. Record access failures rather than using `sudo` to bypass them. Unit names differ across distros; replace placeholders.

### Lab 1 — Identify the booted system

```bash
cat /etc/os-release
uname -r
ps -p 1 -o pid,ppid,stat,comm,args
cat /proc/cmdline
```

**Explain:** Which line identifies the distribution? The running kernel? PID 1? What are kernel arguments used for?

### Lab 2 — Find the root filesystem

```bash
findmnt -T /
findmnt -T /boot
ls -ld /boot /boot/efi /efi 2>/dev/null
```

**Explain:** Are `/` and `/boot` on the same filesystem? Is an ESP mount visible? Why is your answer installation-specific?

### Lab 3 — Identify the boot target (systemd host)

```bash
systemctl get-default
systemctl list-units --type=target --state=active --no-pager
```

**Explain:** Is the default target graphical or non-graphical? Does “target reached” prove every app is healthy?

### Lab 4 — Discover services and distinguish state

```bash
systemctl list-units --type=service --state=running --no-pager
systemctl list-unit-files --type=service --no-pager
```

Choose a unit from the first list and record its full name:

```bash
unit='replace-with-real.service'
systemctl status "$unit" --no-pager
systemctl is-active "$unit"
systemctl is-enabled "$unit"
```

**Explain:** Which queries answer “running now” vs “enabled for activation”? What do `static` and `masked` mean?

### Lab 5 — Inspect a service's definition

```bash
systemctl cat "$unit"
systemctl show "$unit" -p FragmentPath -p DropInPaths -p ExecStart -p User -p Restart
```

**Find:** Where did its unit file come from? Does it use drop-ins? Which account launches the process? Does it have a restart policy?

### Lab 6 — Map dependencies

```bash
systemctl list-dependencies "$unit" --no-pager
systemctl show "$unit" -p Wants -p Requires -p After
```

**Explain:** Why is `After=` alone insufficient to start another service? Which relationships are requirements and which are ordering constraints?

### Lab 7 — View recent system events

```bash
journalctl -b -n 20 --no-pager
journalctl -b -u "$unit" -n 20 --no-pager
journalctl -k -b -n 20 --no-pager
```

**Record:** One timestamp, source, and message from each available category. If denied or empty, record that and continue.

### Lab 8 — Filter journal severity and dates

```bash
journalctl -b -p warning -n 20 --no-pager
journalctl -b --since '1 hour ago' -n 20 --no-pager
journalctl -b -n 1 -o verbose --no-pager
```

**Find:** `MESSAGE`, `_PID`, `_SYSTEMD_UNIT`, `_BOOT_ID`, or `PRIORITY` when available. Why can some fields be absent?

### Lab 9 — Compare boot sessions and retention

```bash
journalctl --list-boots --no-pager
journalctl --disk-usage
ls -ld /run/log/journal /var/log/journal 2>/dev/null
```

**Explain:** Do you have previous boot records? If not, list at least three plausible causes without asserting which one is true.

### Lab 10 — Inspect ordinary log files

```bash
ls -la /var/log
# Run ONE of these only if present and readable:
tail -n 20 /var/log/syslog
tail -n 20 /var/log/messages
```

**Explain:** Why might neither file exist? What distinguishes journal filtering from following a text file?

### Lab 11 — Examine boot timing (systemd host)

```bash
systemd-analyze time
systemd-analyze blame | head -n 15
systemd-analyze critical-chain
```

**Explain:** Which steps contribute to startup time? Why is “top of blame list” not automatically the root cause of a slow login?

### Lab 12 — Investigate unit failures without modifying them

```bash
systemctl --failed --no-pager
systemctl list-units --type=service --all --no-pager
```

If a failure exists and you are allowed to view it, inspect `status`, `show -p Result`, and `journalctl -u`. **Do not restart** it. If none exists, explain what you would do if a service were failing.

### Lab 13 — Read and validate an example unit (no installation)

Use a workspace **in your home directory**, rather than editing `/etc/systemd`:

```bash
mkdir -p "$HOME/linux-boot-lesson"
cat > "$HOME/linux-boot-lesson/demo.service" <<'UNIT'
[Unit]
Description=Teaching example, not installed
[Service]
Type=oneshot
ExecStart=/usr/bin/true
[Install]
WantedBy=multi-user.target
UNIT
cat "$HOME/linux-boot-lesson/demo.service"
# Optional, if installed; only parses/checks the file:
systemd-analyze verify "$HOME/linux-boot-lesson/demo.service"
```

**Explain:** Which section determines process execution? Which describes enablement? The example does **not** run a service or modify PID 1. A verification warning can depend on systemd version or installed executable paths.

### Lab 14 — Diagnose scenarios on paper

For each case, write **three commands** and your working hypothesis before reading the answers:

A. “Service enabled, but not running.”  B. “Service running, but HTTP requests fail.”  C. “Journal has no previous-boot messages.”  D. “App unit changed on disk, but behavior is unchanged.”  E. “Boot feels slow; one unit appears at the top of `blame`.”

## 15. Self-check and answers

1. **Who is PID 1?** The system's initial userspace process; often systemd on conventional hosts, not necessarily in containers.
2. **Bootloader vs initramfs?** Bootloader selects/loads a kernel; initramfs is early userspace helping mount the real root.
3. **Why is root filesystem special?** The runtime directory hierarchy is mounted there; early userspace may need to prepare it.
4. **Daemon vs service vs unit?** Background process vs managed function vs systemd management object.
5. **Enabled vs active?** Future activation configuration vs current state.
6. **Does `After=foo.service` start foo?** No; it sets ordering if both units are activated.
7. **What does `Wants=` do?** Weakly pulls in another unit; does not impose ordering by itself.
8. **`reload` vs `daemon-reload`?** Request app re-read config vs ask systemd to reread unit definitions.
9. **What does `Type=notify` require?** Application support for readiness notification.
10. **Does running mean healthy?** No; verify application function independently.
11. **Why can an `active (exited)` status be valid?** Some one-time units remain logically active after work completes.
12. **What does `journalctl -b -1` require?** A retained and accessible previous boot in the journal.
13. **Why might `journalctl` show nothing?** Access controls, filters, retention, volatile storage, no matching events, or environment limitations.
14. **Why might there be no `/var/log/syslog`?** The system may rely solely on journald or another logging pipeline.
15. **How do journal priority and service failure differ?** Message severity vs unit lifecycle state.
16. **What can a masked unit do?** Its activation is blocked until unmasked (subject to exact masking scope).
17. **How can one inspect the actual unit definition?** `systemctl cat UNIT` and `systemctl show … -p FragmentPath -p DropInPaths`.
18. **What do `.socket` and `.timer` units do?** Event-driven activation via sockets and scheduled activation, respectively.
19. **What should precede a restart during an incident?** Capture state, timestamps, logs, dependencies, and app-health evidence.
20. **Why may a container lack useful `systemctl`?** It may not be booted with systemd as PID 1 or lack a system manager/bus.

**Scenario suggestions (Lab 14):** A: `is-active`, `is-enabled`, `status`; it may simply not have been activated. B: `ss -ltn`, `status`, `journalctl -u`; check listening ports/health. C: `--list-boots`, `--disk-usage`, inspect journal dirs; consider volatile logging/retention. D: `systemctl cat`, `show -p DropInPaths`, and (admin change only) `daemon-reload`; reloading unit definitions does not necessarily restart the program. E: `systemd-analyze time`, `critical-chain`, and per-unit logs; investigate dependency critical path, not duration rank alone.

## 16. Quick command reference

| Task | Command |
| --- | --- |
| PID 1 | `ps -p 1 -o pid,comm,args` |
| Kernel parameters | `cat /proc/cmdline` |
| Root mount | `findmnt -T /` |
| Default target | `systemctl get-default` |
| Running services | `systemctl list-units --type=service --state=running` |
| Installed unit files | `systemctl list-unit-files --type=service` |
| Failed units | `systemctl --failed` |
| Unit overview | `systemctl status UNIT` |
| Unit active state | `systemctl is-active UNIT` |
| Unit enablement | `systemctl is-enabled UNIT` |
| Effective unit contents | `systemctl cat UNIT` |
| Unit properties | `systemctl show UNIT -p ActiveState -p Result` |
| Unit dependencies | `systemctl list-dependencies UNIT` |
| Current boot journal | `journalctl -b` |
| Logs for unit | `journalctl -u UNIT -b` |
| Kernel messages | `journalctl -k -b` |
| Previous boot | `journalctl -b -1` |
| Recent warnings | `journalctl -b -p warning -n 50` |
| Timestamp filter | `journalctl --since '1 hour ago'` |
| Follow logs | `journalctl -f -u UNIT` |
| Structured fields | `journalctl -o verbose -n 1` |
| Journal storage | `journalctl --disk-usage` |
| Timers and sockets | `systemctl list-timers --all`; `systemctl list-sockets --all` |
| Boot timing | `systemd-analyze time`; `systemd-analyze critical-chain` |
| Text log tail | `tail -n 50 FILE` |
| Listener check | `ss -ltn` |

## 17. Further reading and connection to other lessons

- [systemd overview (official manual)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)
- [systemd.unit — dependencies and unit files](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)
- [systemd.service — service types and execution](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
- [journalctl — querying the journal](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)
- Locally: `man bootup`, `man systemd.unit`, `man systemd.service`, `man journalctl` (where available).

**Concept connections:** Processes (PID 1, process supervision), users and permissions (`User=` and log access), filesystems (root mounting, `/boot`, `/run`, `/var`), shell (`stdout`/`stderr` and pipelines), networking (service readiness, sockets).

> **Remember:** Boot establishes a running userspace; the service manager coordinates workloads; logs provide evidence. Diagnose each layer separately, then trace how they interact.
