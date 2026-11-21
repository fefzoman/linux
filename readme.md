# Linux fieldnotes

What happens between typing a command and getting a result? These lessons build a connected picture of Linux: how the kernel runs programs, how files and permissions shape their work, and how services communicate over a network. The material starts with fundamentals and progresses toward practical system investigation.

Start with [Lesson 01 — Linux fundamentals](01-linux-overview.html). Open the HTML file directly in a browser; no build or local server is needed. The course is organized around the HTML lessons.

## Learning structure

### Beginner path

**01 → shell essentials from 07 → 02–05 → rest of 07 → 06 → 09 → 10**

1. **Get comfortable at the terminal (01, then parts of 07).** After the overview, read [arguments, quoting, expansion, and globs](07-shell-and-text-tools.html#2-parsing-quoting-expansions-and-patterns) and [streams, redirection, and pipes](07-shell-and-text-tools.html#4-standard-streams-redirects-pipes). These are the tools you'll use in later labs.
2. **Understand the system (02–05).** Follow files and mounts into the directory tree, then see how processes run and how their credentials determine what they can access.
3. **Work with the system (finish 07, then 06).** Return to [shell and text tools](07-shell-and-text-tools.html) for text processing, scripting, and the remaining practice. Then use those skills to inspect packages, dependencies, and repositories in [package management](06-package-manager.html).
4. **Investigate the system (09–10).** Use service state and logs to check whether an application is running, then follow a network request to find out whether it's reachable.

Lesson numbers also identify the files and their navigation links. Follow the path above when it differs. Lesson 08 is a storage lab you can take after learning mounts in Lesson 02; it is optional on the beginner path.

## Optional track — Computer Architecture Fundamentals (00.1–00.6)

These lessons aren't required for the beginner path. If you're comfortable running commands and have some Python experience, read them in order to follow data through CPU execution, caches, address translation, kernel entry, and device I/O before tracing firmware's handoff to Linux.

| Lesson | Learning objective |
| --- | --- |
| [00.1 — Binary Data & Computer Organization](00-01-binary-and-computer-organization.html) · [Markdown](md/00-01-binary-and-computer-organization.md) | Encode values and explain byte order, layout and the stored-program machine. |
| [00.2 — CPU Architecture & Instruction Execution](00-02-cpu-and-instruction-execution.html) · [Markdown](md/00-02-cpu-and-instruction-execution.md) | Trace instructions, registers and calls; separate ISA behavior from implementation. |
| [00.3 — Memory Hierarchy & CPU Caches](00-03-memory-hierarchy-and-caches.html) · [Markdown](md/00-03-memory-hierarchy-and-caches.md) | Explain locality, cache contention, bandwidth and NUMA effects. |
| [00.4 — Memory Addressing & Virtual Memory](00-04-memory-addressing-and-virtual-memory.html) · [Markdown](md/00-04-memory-addressing-and-virtual-memory.md) | Translate addresses and distinguish mappings, faults and resident pages. |
| [00.5 — CPU Privileges, Interrupts & Concurrency](00-05-privileges-interrupts-and-concurrency.html) · [Markdown](md/00-05-privileges-interrupts-and-concurrency.md) | Trace kernel entry and scheduling; repair shared-state updates. |
| [00.6 — I/O Architecture, Storage & Boot Process](00-06-io-storage-and-boot.html) · [Markdown](md/00-06-io-storage-and-boot.md) | Follow device transfers, cached reads and firmware-to-kernel startup. |

## Linux lessons and context

| Lesson | Focus | What it helps you explain or investigate |
| --- | --- | --- |
| [01 — Linux fundamentals](01-linux-overview.html) · [Markdown](md/01-linux-overview.md) | Kernel vs distribution; terminal vs shell; programs, processes, paths, and users. | How the main components cooperate when you run a command or read a file. |
| [02 — Filesystems](02-filesystems.html) · [Markdown](md/02-filesystems.md) | Inodes, directory entries, hard links, symbolic links, mounts, and VFS. | Why filenames are not file identities, and how multiple filesystems appear under one tree. |
| [03 — Root directory tree](03-root-directory-tree.html) · [Markdown](md/03-root-directory-tree.md) | Path resolution; program locations; configuration, state, logs, and temporary data; `/dev`, `/proc`, and `/sys`. | Where to look for an application's files and how to distinguish stored data from kernel interfaces. |
| [04 — Processes](04-linux-processes.html) · [Markdown](md/04-linux-processes.md) | Process creation and lifecycle, PID relationships, scheduling, memory, file descriptors, jobs, and signals. | What a running program owns, how it connects to other processes, and why it is sleeping, stopped, or consuming resources. |
| [05 — Users, groups, and permissions](05-users-groups-permissions.html) · [Markdown](md/05-users-groups-permissions.md) | Process credentials, ownership, file and directory modes, `umask`, special bits, and ACLs. | Why access succeeds or fails, including when a readable file is blocked by a parent directory. |
| [06 — Package management](06-package-manager.html) · [Markdown](md/06-package-manager.md) | Packages, repositories, dependency resolution, trust, transactions, installed files, and removal. | How software reaches the system, which package owns a file, and what an installation or removal may change. |
| [07 — Shell and text tools](07-shell-and-text-tools.html) · [Markdown](md/07-shell-and-text-tools.md) | Bash quoting and expansion, streams, redirection, pipelines, exit status, text processing, scripts, and 50 practical commands. | How commands receive arguments and exchange data, and how to build useful combinations rather than memorize isolated commands. |
| [09 — Boot, services, and logs](09-boot-services-and-logs.html) · [Markdown](md/09-boot-services-and-logs.md) | Firmware-to-login startup, PID 1, systemd units, dependencies, service state, timers, and the journal. | Why a service did or did not start, how enabled differs from running, and how to find evidence of a failure. |
| [10 — Networking](10-networking.html) · [Markdown](md/10-networking.md) | Interfaces, packets, IP addressing, routing, DNS, transport protocols, sockets, firewalls, NAT, and namespaces. | Where a connection breaks: name resolution, routing, a listening socket, transport, or application behavior. |

## Practical administration and source builds

| Lesson | What you’ll practice |
| --- | --- |
| [08 — Storage and devices](08-storage-and-devices.html) | Identify devices, distinguish partitioning from formatting, and check a scratch filesystem image. |
| [11 — Network services and file sharing](11-network-services-and-file-sharing.html) | Find persistent configuration, verify SSH on a private guest, and rehearse a file sync locally. |
| [12 — Desktops and virtualization](12-desktops-and-virtualization.html) | Inspect desktop and print services, and distinguish a VM’s kernel from a container’s namespaces. |
| [13 — Building software from source](13-building-software.html) | Build multiple C files with Make and understand staged installation. |

## Optional track — Linux systems programming in C

Start after the basic shell and process lessons. Use Lesson 13 for a refresher on C builds. Each lesson has a small program you can compile and run without root.

1. [14 — Linux file I/O in C](14-linux-file-io-in-c.html): descriptor I/O, short transfers, filesystem events, locking, and readiness.
2. [15 — Linux processes and threads in C](15-linux-processes-and-threads-in-c.html): child cleanup, signals, clocks, thread coordination, memory, and privileges.
3. [16 — Linux IPC, sockets, and terminals](16-linux-ipc-sockets-and-terminals.html): message queues, shared memory, socket streams, and pseudoterminals.

The practical lessons point to Brian Ward’s *How Linux Works* (3rd edition); the C track points to Michael Kerrisk’s *The Linux Programming Interface*. Both are in [`books/`](books/).

## How to study

Read the explanation first, then use the diagrams and command examples to trace the mechanism on your own machine. Work through the available labs and self-checks before returning to command references. Aim to explain the result, not just reproduce the output.

Keep connecting later topics to earlier ones. A service is a process running with credentials; it reads configuration through paths and permissions, comes from installed software, and may expose a network socket. A failed request can involve any of those layers.

## Practice environment and safety

The pre-Linux Python experiments use the standard library; native samples require a C11 compiler. Portable examples support Linux/macOS on x86-64 and ARM64; `/proc`, `/sys`, affinity and device tools are labeled Linux-only. Samples are bounded and need no root access.

For the existing Linux lessons, use a Linux environment with Bash and common GNU utilities for the exercises. Package-manager examples differ by distribution; the boot and service lesson targets systemd-based hosts. Networking uses `ip` and `ss`, with additional tools marked where needed. Minimal containers and other restricted environments may not expose all the services, devices, or logs shown in the lessons.

Prefer a disposable Linux VM for administrative experiments. Use your own workspace for file and permission exercises, start with read-only inspection, and follow each lesson's safety notes. Do not treat administrative examples as commands to run blindly, especially package removal, permission changes, service operations, or network reconfiguration on a machine you access over SSH.

## Repository layout

- **Numbered HTML files** are the browser-readable lessons.
- **[`md/`](md/)** contains the corresponding Markdown lesson text.
- **[`assets/`](assets/)** contains the shared lesson stylesheet, browser interactions, and theme loader. Local PNG lesson diagrams live in [`md/images/`](md/images/).
- **[`books/`](books/)** contains additional reading: Brian Ward's *How Linux Works* (3rd edition) and Michael Kerrisk's *The Linux Programming Interface*.

## Markdown and HTML parity

The pre-Linux pages start from their Markdown with the `markdown-to-html` skill’s collection adapter (`scripts/convert.py`), using Lesson 01 as the UI shell. Each has three editable, accessible inline SVG diagrams styled by `assets/lesson.css`; reading them needs no JavaScript, renderer, or build step. Root HTML links target other HTML lessons.

The Markdown retains the original PNG overview and includes the two additional native figures. Convert inspected sources with `--trusted-html` to preserve those figures. Render to a fresh directory, then replace each overview PNG figure with its corresponding authored SVG from the committed HTML; plain regeneration does not retain that mapping. Preserve the original images in `md/images/`, and keep both versions synchronized when editing. Check the finished pages with the skill’s `scripts/check_diagrams.py` and browser checks before replacing committed HTML.
