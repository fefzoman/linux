# 01 — Linux fundamentals: the big picture

> **Goal:** understand what Linux *is*, how its components cooperate, and what happens when you run a command.


## 1. What is Linux?

**Strictly speaking, Linux is a kernel**: the core software that manages CPU time, memory, devices, processes, and access to files. In everyday speech, *Linux* usually means a complete **Linux distribution**—a usable operating system assembled around that kernel.

A distribution adds programs and libraries, a package manager, system services, configuration, and sometimes a graphical desktop. **Ubuntu, Debian, and Fedora** are examples. They all use the Linux kernel, but may ship different kernel versions, packages, defaults, and release policies.

<img src="images/0101-distribution_and_kernel.png" alt="Two distributions built around the Linux kernel" width="675">

| Term | Meaning | Example |
| --- | --- | --- |
| **Kernel** | Core program controlling shared machine resources | Linux kernel |
| **Distribution (distro)** | Kernel plus user-space software and configuration | Ubuntu, Debian, Fedora |
| **Package manager** | Installs and updates software packages | `apt` (Debian/Ubuntu), `dnf` (Fedora) |
| **Open source** | Source code can be inspected and reused under its licenses | The Linux kernel is licensed under GPLv2 |

**Mental model:** The kernel is the engine; the distribution is the complete vehicle. Two distributions can feel different even though they use the same underlying kernel family.

## 2. The three main layers

<img src="images/0102-system_layers.png" alt="User space, kernel, and hardware" width="675">

1. **Hardware:** CPU executes instructions; RAM holds active data; SSD/HDD stores persistent data; devices exchange information.
2. **Kernel space:** The kernel schedules processes, manages virtual memory, implements networking and filesystem interfaces, and works with device drivers.
3. **User space:** Applications, servers, shells, and graphical programs run here. Ordinary applications cannot directly perform privileged kernel operations.

Applications cross the boundary by requesting **system calls**. For example, `open()`/`read()` ask the kernel to open and read a file; `write()` requests output. The kernel validates the request and uses the appropriate filesystem or driver. The program does **not** normally talk to an SSD directly.

> **Important distinction:** a **shell command** (for example, `ls`) is not itself a *system call*. A command is handled by the shell or a user-space program; that program may then make many system calls.

### Where does Linux start during boot?

<img src="images/0103-boot_sequence.png" alt="Simplified Linux startup sequence" width="675">

Typical sequence: **firmware → bootloader → kernel → initramfs / early user space → init on the real root filesystem → services → login**.

**Linux itself starts when the kernel begins executing.** Firmware and the bootloader prepare that handoff; the kernel then stays running underneath all user-space programs, including init, services, and your shell.

1. **Firmware — prepare the machine.** After power-on, UEFI or legacy BIOS initializes enough hardware to find a bootable device. UEFI normally launches an EFI program from the EFI System Partition; legacy BIOS starts boot code from a disk's boot sector. Control passes to the bootloader.

2. **Bootloader — load Linux into memory.** A bootloader such as GRUB or systemd-boot selects a boot entry, loads the kernel image and usually an initramfs image into RAM, and passes boot parameters, such as which root filesystem to use. It then transfers execution to the kernel.

3. **Kernel — establish the operating system's core.** The kernel initializes memory management, process scheduling, and built-in drivers. It unpacks the initramfs, if supplied, and starts its `/init` program as **PID 1** (process ID 1), the first user-space process. User space now exists, even though the installed system's files may still be inaccessible.

4. **initramfs — make the real root accessible.** The *initial RAM filesystem* provides a small, temporary user-space environment. Its tools can load additional kernel drivers, unlock encrypted storage, or assemble logical volumes before mounting the installed system's root filesystem. This solves a bootstrapping problem: drivers or tools needed to reach the disk cannot be loaded from that disk until it is accessible. The early init then switches to the mounted root.

5. **Init on the real root — take over system startup.** The real root filesystem becomes `/`, the base of the system's directory tree. Early init hands over to the installed init program, commonly `systemd`, while retaining PID 1. This changes the user-space environment; it does not restart the kernel. Without an initramfs, a suitably configured kernel can mount root and start init directly. See the [kernel's initramfs documentation](https://www.kernel.org/doc/html/v6.1/filesystems/ramfs-rootfs-initramfs.html#what-is-initramfs).

6. **Services — bring up the configured system.** Init coordinates filesystem mounts and starts background programs for logging, networking, and other facilities. On systemd systems, dependencies and ordering rules determine startup; independent work can run in parallel. See the [systemd boot sequence](https://www.freedesktop.org/software/systemd/man/261/bootup.html).

7. **Login — start a user session.** A console login service, graphical login manager, or SSH server authenticates the user and starts a shell or desktop session. A shell is therefore a user-space program started well after the kernel. Other services may still be starting when login becomes available.

This is a common host boot path, with variations: UEFI can launch a kernel directly, and not every system uses systemd or needs an initramfs. Containers normally share the host's running kernel and start their own user-space processes without repeating firmware and bootloader stages.

For a deeper walkthrough, see [lesson 09: boot, services, and logs](09-boot-services-and-logs.md#2-complete-boot-sequence-power-button-to-login).

## 3. Terminal, shell, command, and kernel are different things

- **Terminal:** The interface where you type and see text (a terminal application or console).
- **Shell:** A program (such as `bash` or `zsh`) that parses command lines, expands variables and paths, and runs commands.
- **Command:** Something the shell can execute: a shell builtin (such as `cd`) or an external program (such as `cat`).
- **Kernel:** Provides protected system services to the processes that are running.

<img src="images/0104-terminal_shell_command.png" alt="What happens when a terminal command is entered" width="675">

Example:

```bash
cat /etc/os-release
```

**What happens:** you type into a terminal → the shell interprets `cat /etc/os-release` → it launches the `cat` executable as a process → that process asks the kernel to open/read the file → it writes the resulting bytes to standard output, which the terminal displays.

```bash
pwd                 # Print current directory (often a shell builtin)
cd ~                # Change the shell's current directory (builtin)
ls                  # List entries (typically an external program)
```

The `#` text above is a comment; when writing your own commands, you can omit it. Some tutorials show a `$` prompt: **do not type the `$`**.

## 4. Program vs process

A **program** is executable code stored on disk. A **process** is a running instance of a program, with an ID (**PID**), execution state, and virtual address space managed by the kernel. Running the same program twice normally creates separate processes.

<img src="images/0105-programs_and_processes.png" alt="A single program can produce multiple processes" width="675">

| | Program | Process |
| --- | --- | --- |
| What is it? | Executable instructions stored in a file | An executing instance of instructions |
| Identification | Filesystem pathname (e.g. `/usr/bin/sleep`) | PID (e.g. `4201`) |
| Existence | Persists on disk until modified/removed | Exists while executing or awaiting collection |
| Example | The `sleep` executable | A running `sleep 120` process |

Linux can run many processes *concurrently*. The **scheduler** decides which runnable process gets CPU time. On multiple cores, multiple processes can run in parallel. Each process has its own virtual memory mappings and resource handles; they are not necessarily copies of every underlying physical page.

```bash
whoami                  # Current username
id                      # User and group identities
ps -p $$ -o pid,comm    # PID and name of the current shell
```

Here `$\$` is a shell expansion containing the current shell's PID in common POSIX-like shells. The shell itself is a running process.

## 5. One directory tree: paths, files, and home

Linux exposes a **single directory hierarchy** starting at `/` (the *root directory*). Other disks and filesystems can be made accessible inside that tree through **mount points**; they do not require Windows-style drive letters.

<img src="images/0106-directory_hierarchy.png" alt="Directory hierarchy and the home directory" width="675">

```text
/
├── home/
│   └── alex/
│       └── notes.txt
├── etc/
├── usr/
├── var/
├── tmp/
└── proc/
```

| Location | Typical role |
| --- | --- |
| `/` | Root of the pathname hierarchy |
| `/home/<user>` | A regular user's personal files |
| `/etc` | Host/system configuration |
| `/usr` | Many installed programs, libraries, and shared resources |
| `/var` | Variable data such as logs and caches |
| `/tmp` | Temporary files |
| `/proc` | Virtual information about processes and the kernel |

**Absolute path:** `/home/alex/notes.txt` starts at `/`. **Relative path:** `notes.txt` is interpreted from the current directory. **`~`** expands to your home directory in the shell (not always `/home/...`, e.g. root's home is often `/root`). **`.`** means the current directory; **`..`** means its parent.

```bash
pwd          # Where am I?
ls /         # Entries directly under the root directory
cd ~         # Go to my home directory
ls -la       # Detailed listing, including hidden dotfiles
```

**Do not confuse** `/` (directory-tree root) with **root** (the privileged administrator account).

### File, filesystem, and mount point—preview

- A **file** is an object with content and metadata; a directory associates names with filesystem objects.
- A **filesystem** (such as ext4 or XFS) defines how files and directories are organized and stored.
- A **mount point** is a location where a filesystem becomes accessible in the Linux directory tree.

We will study filesystems, inodes, hard links, symbolic links, and mounts in a separate lesson.

## 6. Users, groups, and permissions

A Linux user has a numeric **UID**, and groups have **GIDs**. Processes carry credentials; files store ownership and permission metadata. When a process tries to access a file, the kernel checks whether the request is permitted.

<img src="images/0107-ownership_and_permissions.png" alt="Access control involves users, process credentials, and file metadata" width="675">

Example listing:

```text
-rw-r----- 1 alex dev 24 Oct 19 10:00 notes.txt
```

Read it as: `-` regular file; owner `alex` can **read/write** (`rw-`); members of group `dev` can **read** (`r--`); other users have **no permissions** (`---`). Actual access can also be affected by directory traversal permissions, ACLs, and other security controls.

```bash
id                   # Your UID, GID, and groups
ls -l ~/notes.txt     # Metadata if this file exists
```

The **root user** has extensive administrative privileges; for this lesson, work as a normal user and avoid `sudo`.

## 7. Connect the concepts: reading one file

The command below illustrates nearly every concept in this lesson:

```bash
cat /etc/os-release
```

1. **Terminal:** displays what you type.
2. **Shell process:** interprets the command and starts `cat`.
3. **`cat` process:** requests that a file be opened and read.
4. **Kernel:** resolves the path, checks permissions, and accesses the filesystem (or cached file contents).
5. **Hardware / cache:** supplies the bytes as needed.
6. **Terminal:** displays the text written by `cat` to standard output.

**Key rule:** applications request resources; the kernel manages access; filesystems organize stored data; the shell is simply one application that helps you interact with the system.

## 8. Check your understanding

Try to answer **without looking back**:

1. Why is Ubuntu a distribution but the Linux kernel is not?
2. When you type `ls`, which component parses the command, and which component manages file access?
3. What is the difference between a stored executable and its running process?
4. Is `/` the same thing as the root user? Why not?
5. Why can two `sleep` processes have different PIDs while using the same executable?
6. Why is `/proc` different from a normal directory stored on an SSD?

**Next:** Complete the hands-on exercises below. Later lessons cover filesystem layout, inodes, hard links, symbolic links, mount points, and permissions in depth.

---

### Exercise 9 — Hands-on practice

> **Goal:** verify the concepts above using only a regular user's terminal. **No `sudo` required.** Commands below are written for a typical Linux shell (such as Bash).

**How to work:** Run the commands, inspect the output, and write one or two sentences explaining *why* you see it. Output and home-directory paths will differ between machines.

### Exercise 1 — Identify the kernel and distribution

```bash
uname -s            # Kernel name
uname -r            # Kernel release
uname -m            # Machine architecture
cat /etc/os-release # Distribution details
```

**Observe:** Which output describes the Linux kernel? Which describes the distribution? Find `NAME` and `VERSION_ID` in `/etc/os-release` (if present).

**Reason:** If two computers both say `Linux` under `uname -s`, do they necessarily use the same distribution? *Explain.*

### Exercise 2 — Explore the single directory tree

```bash
pwd                 # Current directory
ls /                # List top-level entries
cd ~                # Move home
pwd
ls -la              # Include hidden entries
cd ..               # Move to parent
pwd
cd ~                # Return home
```

**Observe:** Record the absolute path to your home directory. Locate `/etc`, `/usr`, and `/proc` in the root directory (directory availability can vary by environment).

**Reason:** How do `/`, `~`, `.`, and `..` differ? Why isn't your home directory necessarily `/home/user`?

### Exercise 3 — Create and inspect one file (safe workspace)

First check whether the directory already exists, and **choose another name if it does**:

```bash
ls -ld ~/linux-overview-practice
```

If `ls` says it doesn't exist, create it:

```bash
mkdir ~/linux-overview-practice
cd ~/linux-overview-practice
printf 'Learning Linux\n' > note.txt
pwd
ls -l
cat note.txt
```

**Observe:** `mkdir` creates a directory, `printf` emits text, and `>` redirects that text to a file. `>` **overwrites** an existing destination; don't test it on valuable files.

Now append a line rather than replacing the file:

```bash
printf 'Second line\n' >> note.txt
cat note.txt
```

**Reason:** How do `>` and `>>` differ? What does the `-rw-r--r--`-like mode in `ls -l` represent? (Your exact mode may differ.)

### Exercise 4 — Inspect your identity and shell process

```bash
whoami
id
ps -p $$ -o pid,comm
```

**Observe:** Find your username, UID, GID, group membership, and the shell's PID.

**Reason:** Why does the shell have a PID? Why do file permissions use IDs rather than only names?

### Exercise 5 — Observe an external program becoming a process

Run these in the same shell:

```bash
sleep 120 &              # Run in background
child_pid=$!             # PID of most recent background job
ps -p "$child_pid" -o pid,ppid,comm
kill "$child_pid"        # Stop only that process
```

**Observe:** The `sleep` program is stored on disk; the displayed PID represents this particular running instance. The PPID column shows its parent process ID.

**Reason:** What changes if you run `sleep 120 &` twice? Does the underlying executable become two separate files?

> `kill` here uses the PID captured from **your own** background command. If the process has already exited, `ps` may show nothing and `kill` may report that no such process exists.

### Exercise 6 — Discover documentation

```bash
man uname
```

Find the option for printing the CPU architecture. Use `q` to quit the manual, then run the appropriate `uname` command. If `man` is unavailable, try `uname --help`.

**Reason:** What's the advantage of checking local documentation instead of memorizing every flag?

### Exercise 7 — Self-check: explain the complete flow

Describe, in six short steps, what happens after you type:

```bash
cat /etc/os-release
```

Use each term accurately: **terminal, shell, program, process, kernel, filesystem**. Then explain what the command tells you about a **distribution** versus a **kernel**.

#### Practice checklist

- [ ] I can separate the terminal, shell, and kernel.
- [ ] I can identify the kernel release and distribution.
- [ ] I can navigate with absolute paths and `~`.
- [ ] I can tell a program from a process and identify a PID.
- [ ] I can identify a file's owner and basic permission bits.
- [ ] I can explain how `cat` obtains bytes from a file.

#### Optional cleanup

Only if you created the practice directory above and want to remove it:

```bash
cd ~/linux-overview-practice
rm -i note.txt
cd ~
rmdir ~/linux-overview-practice
```

`rm -i` asks before removing the file. `rmdir` removes only an **empty** directory.

## 10. Command reference

| Command / syntax | Purpose |
| --- | --- |
| `uname -s`, `uname -r`, `uname -m` | Kernel name, release, hardware architecture |
| `cat /etc/os-release` | Show distribution metadata |
| `pwd`, `cd`, `ls -la` | Locate yourself and inspect directories |
| `mkdir`, `printf`, `cat` | Create directory, emit text, read file |
| `>` vs `>>` | Replace file contents vs append output |
| `whoami`, `id` | Inspect your user and group identity |
| `ps -p $$ -o pid,comm` | Inspect the current shell's process |
| `sleep 120 &`, `$!`, `kill` | Start, identify, and stop a background process |
| `man`, `--help` | Discover documentation and options |

---

[← Pre-Linux 00.6 — I/O Architecture, Storage & Boot Process](00-06-io-storage-and-boot.md)
