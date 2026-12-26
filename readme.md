# Linux fieldnotes

What happens between typing a command and getting a result? These lessons build a connected picture of Linux: how the kernel runs programs, how files and permissions shape their work, and how services communicate over a network. The material starts with fundamentals and progresses toward practical system investigation.

Open the [course index](index.html) in your browser to browse all lessons, or go straight to [Lesson 01 — Linux fundamentals](01-linux-overview.html#start). No build or local server is needed to read the lessons.

Use the [Linux command-line inventory](cli-tool/index.html) for hands-on practice with utilities, from text processing and file search to monitoring, troubleshooting, and modern alternatives.

For offline reading, open the checked-in [linux-fieldnotes-offline.html](linux-fieldnotes-offline.html) in a browser. Refresh this copy with `python3 scripts/bundle-offline.py` after editing the course. The latest **Offline course** run under **Actions** also provides a fresh HTML download. External references still need internet, and some labs require a Linux environment.

## Learning structure

### Beginner path

1. **Get comfortable at the terminal (01–02).** After the overview, learn [quoting and expansion](02-shell-and-text-tools.html#2-parsing-quoting-expansions-and-patterns) and [streams, redirection, and pipes](02-shell-and-text-tools.html#4-standard-streams-redirects-pipes). Run [shell Labs 1–12](02-shell-and-text-tools.html#lab-1--create-an-isolated-workspace) in order. Lessons 06 and 10 link back to the optional follow-ups.
2. **Understand the system (03–06).** Follow files and mounts into the directory tree, then see how processes run and how their credentials determine what they can access.
3. **Work with the system (07–08).** Inspect packages, dependencies, and repositories. Lesson 08 is an optional storage lab you can take any time after Lesson 03.
4. **Investigate the system (09–10).** Use service state and logs to check whether an application is running, then follow a network request to find out whether it's reachable. Continue through Lesson 11 and the [isolation section of Lesson 12](12-desktops-and-virtualization.html#container-model) before the capstone.

Follow the numbers shown on the pages and in the tables below. Some Linux lesson filenames still use the old numbers so existing links keep working.

## Optional track — Computer Architecture Fundamentals (A1–A6)

These lessons aren't required for the beginner path. If you're comfortable running commands and have some Python experience, read them in order to follow data through CPU execution, caches, address translation, kernel entry, and device I/O before tracing firmware's handoff to Linux.

| Lesson | Learning objective |
| --- | --- |
| [A1 — Binary Data & Computer Organization](A1-binary-and-computer-organization.html) | Encode values and explain byte order, layout and the stored-program machine. |
| [A2 — CPU Architecture & Instruction Execution](A2-cpu-and-instruction-execution.html) | Trace instructions, registers and calls; separate ISA behavior from implementation. |
| [A3 — Memory Hierarchy & CPU Caches](A3-memory-hierarchy-and-caches.html) | Explain locality, cache contention, bandwidth and NUMA effects. |
| [A4 — Memory Addressing & Virtual Memory](A4-memory-addressing-and-virtual-memory.html) | Translate addresses and distinguish mappings, faults and resident pages. |
| [A5 — CPU Privileges, Interrupts & Concurrency](A5-privileges-interrupts-and-concurrency.html) | Trace kernel entry and scheduling; repair shared-state updates. |
| [A6 — I/O Architecture, Storage & Boot Process](A6-io-storage-and-boot.html) | Follow device transfers, cached reads and firmware-to-kernel startup. |

## Linux lessons and context

| Lesson | Focus | What it helps you explain or investigate |
| --- | --- | --- |
| [01 — Linux fundamentals](01-linux-overview.html) | Kernel vs distribution; terminal vs shell; programs, processes, paths, and users. | How the main components cooperate when you run a command or read a file. |
| [02 — Shell and text tools](02-shell-and-text-tools.html) | Bash quoting and expansion, streams, redirection, pipelines, exit status, text processing, scripts, and 50 practical commands. | How commands receive arguments and exchange data, and how to build useful combinations rather than memorize isolated commands. |
| [03 — Filesystems](03-filesystems.html) | Inodes, directory entries, hard links, symbolic links, mounts, and VFS. | Why filenames are not file identities, and how multiple filesystems appear under one tree. |
| [04 — Root directory tree](04-root-directory-tree.html) | Path resolution; program locations; configuration, state, logs, and temporary data; `/dev`, `/proc`, and `/sys`. | Where to look for an application's files and how to distinguish stored data from kernel interfaces. |
| [05 — Processes](05-linux-processes.html) | Process creation and lifecycle, PID relationships, scheduling, memory, file descriptors, jobs, and signals. | What a running program owns, how it connects to other processes, and why it is sleeping, stopped, or consuming resources. |
| [06 — Users, groups, and permissions](06-users-groups-permissions.html) | Process credentials, ownership, file and directory modes, `umask`, special bits, and ACLs. | Why access succeeds or fails, including when a readable file is blocked by a parent directory. |
| [07 — Package management](07-package-manager.html) | Packages, repositories, dependency resolution, trust, transactions, installed files, and removal. | How software reaches the system, which package owns a file, and what an installation or removal may change. |
| [08 — Storage and devices](08-storage-and-devices.html) (optional lab) | Device discovery, partitions, and filesystems. | Identify devices, distinguish partitioning from formatting, and check a scratch filesystem image. |
| [09 — Boot, services, and logs](09-boot-services-and-logs.html) | Firmware-to-login startup, PID 1, systemd units, dependencies, service state, timers, and the journal. | Why a service did or did not start, how enabled differs from running, and how to find evidence of a failure. |
| [10 — Networking](10-networking.html) | Interfaces, packets, IP addressing, routing, DNS, transport protocols, sockets, firewalls, NAT, and namespaces. | Where a connection breaks: name resolution, routing, a listening socket, transport, or application behavior. |

## Practical administration and source builds

| Lesson | What you’ll practice |
| --- | --- |
| [11 — Network services and file sharing](11-network-services-and-file-sharing.html) | Find persistent configuration, verify SSH on a private guest, and rehearse a file sync locally. |
| [12 — Desktops and virtualization](12-desktops-and-virtualization.html) | Distinguish shared-kernel containers from VMs; trace filesystem views, signals, and container startup. Desktop and printing details are optional. |
| [13 — Building software from source](13-building-software.html) | Build multiple C files with Make and understand staged installation. |

## Optional track — Linux systems programming in C

Start after the shell, process, and networking lessons. Use Lesson 13 to build the first supplied C program; Lessons 14–16 assume basic C. You can skip the C track and still do the capstone and advanced operations labs. Each lesson has a small program you can compile and run without root.

1. [14 — Linux file I/O in C](14-linux-file-io-in-c.html): descriptor I/O, short transfers, filesystem events, locking, and readiness.
2. [15 — Linux processes and threads in C](15-linux-processes-and-threads-in-c.html): child cleanup, signals, clocks, thread coordination, memory, and privileges.
3. [16 — Linux IPC, sockets, and terminals](16-linux-ipc-sockets-and-terminals.html): message queues, shared memory, socket streams, and pseudoterminals.

The practical lessons point to Brian Ward’s *How Linux Works* (3rd edition); the C track points to Michael Kerrisk’s *The Linux Programming Interface*. These are optional references; book files are not included in the repository.

## Optional track — Advanced Linux performance and operations

Start after the [Lesson 17 capstone](17-linux-systems-deep-dive.html#capstone) and take Lessons 18–25 in order. Follow a daily reporting service from [profiling a slow refresh](18-profiling-and-tracing.html#measure) through recovery to a [go/no-go release decision](25-platform-operations.html#report-go-no-go). Keep your evidence and conclusions from each lab for the next one. The lessons draw on Gregg’s *Systems Performance* and Nemeth et al.’s *UNIX and Linux System Administration Handbook*. Run local examples from the repository root with Bash, Python 3, and curl; production evidence is supplied, so no cloud account or cluster is needed.

| Lesson | What you’ll practice |
| --- | --- |
| [18 — Profiling and tracing](18-profiling-and-tracing.html) | Distinguish CPU work from waits, read flame graphs, and choose kernel events or request traces. |
| [19 — Benchmarking and capacity planning](19-benchmarking-and-capacity.html) | Design a valid load test, interpret tail latency, and set a capacity target. |
| [20 — Resource and cloud performance](20-resource-and-cloud-performance.html) | Diagnose CPU, memory locality, I/O and network queues, or contention outside a guest. |
| [21 — Production network services](21-production-network-services.html) | Follow physical paths, dynamic routing, DNS authorities, web proxies, and mail queues. |
| [22 — Centralized identity and fleet automation](22-identity-and-fleet-automation.html) | Diagnose directory-backed logins and plan idempotent configuration and staged releases. |
| [23 — Storage and file service operations](23-storage-and-file-service-operations.html) | Separate rebuild from restore, explain snapshot usage, and troubleshoot shared files. |
| [24 — Monitoring and alerting](24-monitoring-and-alerting.html) | Interpret metrics, calculate error rates, and correlate alerts with logs and traces. |
| [25 — Cloud, kernel, and data-center operations](25-platform-operations.html) | Evaluate a cluster rollout, plan a kernel change, and identify shared failure domains. |

## How to study

Use [Lesson 17 — Linux systems deep dive](17-linux-systems-deep-dive.html) as a capstone after Lesson 12 (or Lesson 16 if you take the optional C track). Each area links to hands-on work and leads into a [worked service investigation](17-linux-systems-deep-dive.html#capstone) and a [safe publication lab](17-linux-systems-deep-dive.html#publish-lab). For maintainers, the [curriculum review ledger](curriculum-review.md) records the dependency map and verification boundaries.

Two optional readings go with the investigation exercises:

- Brendan Gregg, *Systems Performance: Enterprise and the Cloud*, 2nd ed. (2021): use chapter 2 and appendix A with the [performance baseline and resource checks](17-linux-systems-deep-dive.html#performance-baseline), chapter 9 with [storage metrics](17-linux-systems-deep-dive.html#storage), and chapter 10 with [request latency](10-networking.html#request-latency).
- Evi Nemeth, Garth Snyder, Trent R. Hein, Ben Whaley, and Dan Mackin, *UNIX and Linux System Administration Handbook*, 5th ed. (2017): use chapters 2 and 10 with [service and log evidence](09-boot-services-and-logs.html#missing-log-evidence), chapter 20 with the [backup restore check](08-storage-and-devices.html#restore-check), and chapters 28–29 with the [capstone](17-linux-systems-deep-dive.html#capstone).

| Area | What to explain and diagnose |
| --- | --- |
| [Architecture](17-linux-systems-deep-dive.html#architecture) | Kernel and userspace, system calls, and how kernel entry differs from a context switch. |
| [Processes](17-linux-systems-deep-dive.html#processes) | PID and thread identity, fork/exec inheritance, signals, zombies, and reaping. |
| [Memory](17-linux-systems-deep-dive.html#memory) | Virtual memory, RSS/PSS, page cache, swap, pressure, and host vs cgroup OOM evidence. |
| [CPU](17-linux-systems-deep-dive.html#cpu) | Scheduling, context switches, load average, and quota throttling despite idle CPUs. |
| [Filesystems](17-linux-systems-deep-dive.html#filesystems) | Inodes, descriptors, mounts, ext4 and XFS journaling and maintenance differences. |
| [Storage](17-linux-systems-deep-dive.html#storage) | Map files to block devices and distinguish IOPS, throughput, and latency. |
| [Services](17-linux-systems-deep-dive.html#services) | Separate systemd timer activation, service outcome, and journald evidence. |
| [Permissions](17-linux-systems-deep-dive.html#permissions) | Users and groups, ACL masks, sudo policy, and running vs file capabilities. |
| [Isolation](17-linux-systems-deep-dive.html#isolation) | Namespace views versus hierarchical cgroup resource limits. |
| [Shell](17-linux-systems-deep-dive.html#shell) | Pipes, redirection order, subshells, and exit codes. |

Read the explanation first, then use the diagrams and command examples to trace the mechanism on your own machine. Work through the available labs and self-checks before returning to command references. Aim to explain the result, not just reproduce the output.

Keep connecting later topics to earlier ones. A service is a process running with credentials; it reads configuration through paths and permissions, comes from installed software, and may expose a network socket. A failed request can involve any of those layers.

## Practice environment and safety

The optional architecture track’s Python experiments use the standard library; native samples require a C11 compiler. Portable examples support Linux/macOS on x86-64 and ARM64; `/proc`, `/sys`, affinity and device tools are labeled Linux-only. Samples are bounded and need no root access.

For the existing Linux lessons, use a Linux environment with Bash and common GNU utilities for the exercises. Package-manager examples differ by distribution; the boot and service lesson targets systemd-based hosts. Networking uses `ip` and `ss`, with additional tools marked where needed. Minimal containers and other restricted environments may not expose all the services, devices, or logs shown in the lessons.

Prefer a disposable Linux VM for administrative experiments. Use your own workspace for file and permission exercises, start with read-only inspection, and follow each lesson's safety notes. Do not treat administrative examples as commands to run blindly, especially package removal, permission changes, service operations, or network reconfiguration on a machine you access over SSH.

