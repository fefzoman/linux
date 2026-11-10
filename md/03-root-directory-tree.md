# 03 — The Linux root directory tree

> **Goal:** understand *why* Linux directories exist, what belongs in each one, how paths are resolved, and why some directories lead to other filesystems or kernel interfaces.


## 1. One directory tree, not a collection of drive letters

Linux presents a **single directory namespace** whose starting point is **`/`**, the *root directory*. Every absolute pathname starts at `/`, even when its data lives on another disk, another partition, memory, or a remote server.

<img src="images/0301-root_tree.png" alt="An overview of the Linux directory hierarchy" width="675">

For example, `/home/alex/notes.txt` is a path with these components:

```text
/                 root directory
└── home/         entry within /
    └── alex/     entry within /home
        └── notes.txt
```

**A directory is not merely a visual folder.** On an inode-based filesystem (such as ext4), a directory contains mappings from names to filesystem objects. Path lookup follows those mappings, with the kernel also handling symbolic links and mount points. You do **not** need a separate disk for each top-level directory: the layout is a logical namespace.

> **Important distinction:** `/` is the *directory-tree root*; `/root` is typically the **root administrator's home directory**. Your own home is commonly `/home/<username>`, though that is not guaranteed. `~` is shell syntax for the current user's home directory, not a physical directory name.

## 2. How paths work

| Expression | Kind | Meaning |
| --- | --- | --- |
| `/etc/os-release` | Absolute path | Starts from `/`, independent of your working directory |
| `docs/note.txt` | Relative path | Starts from the current working directory |
| `./note.txt` | Relative path | `.` means the current directory |
| `../note.txt` | Relative path | `..` means the parent directory |
| `~/notes.txt` | Shell expansion | `~` expands to your home directory in supported shell contexts |
| `/` | Root directory | The top of the namespace |

<img src="images/0302-path_navigation.png" alt="Absolute and relative paths" width="675">

Assume your current directory is `/home/alex/projects/app`:

```bash
pwd
# /home/alex/projects/app

cat /etc/os-release       # absolute: start at /
cat ./README.md           # relative: start here
ls ../                   # list /home/alex/projects
cd ~                     # go to your home directory
```

`pwd` prints the working directory; `cd` changes it **in the current shell**. `cd /` goes to the namespace root; `cd ~` goes home; `cd ..` goes up one level. Shell expansion of `~` is different from kernel path resolution: the shell expands it before a program receives the path.

**Related special names:** Hidden files begin with `.` (for example, `~/.bashrc`), but `.` and `..` have special directory-navigation meanings. Case matters: `notes.txt` and `Notes.txt` are normally distinct names. Quotes protect paths containing spaces: `cd "$HOME/My Projects"`.

### Following a pathname: what the kernel does

To open `/home/alex/notes.txt`, the kernel conceptually starts at `/`, looks up `home`, then `alex`, then `notes.txt`, checking traversal permissions as needed. A component may be a **symbolic link** (redirecting lookup to another pathname), and stepping into a **mount point** switches to the mounted filesystem. This is why the tree can look seamless even when its pieces have different backing storage.

## 3. Directory purposes: a map, not a law of physics

Most Linux systems follow the **Filesystem Hierarchy Standard (FHS)** and/or distribution-specific conventions. These describe *where certain kinds of data belong*. They do **not** mean that the kernel requires every directory to exist or that a name alone grants permission to write there. Minimal containers and embedded systems can differ greatly from a desktop distribution.

<img src="images/0303-directory_roles.png" alt="Directories grouped by the kind of data they hold" width="675">

### Common top-level directories

| Path | Primary role | Typical contents / important detail |
| --- | --- | --- |
| `/` | Root of the directory namespace | Every absolute path begins here |
| `/bin` | Essential user commands (historically) | `cat`, `ls`; often a symlink to `/usr/bin` today |
| `/sbin` | Essential administration commands (historically) | System utilities; often redirects into `/usr` |
| `/lib`, `/lib64` | Essential shared libraries / loader paths | Often symlinks into `/usr/lib*` |
| `/boot` | Boot-related files | Kernel images, initramfs, bootloader assets; arrangement varies |
| `/dev` | Device nodes and interfaces | `/dev/null`, `/dev/tty`, disk/device names |
| `/etc` | Machine-wide configuration | `/etc/os-release`, `/etc/hosts`, service configs |
| `/home` | Regular users' home directories | `/home/alex`, personal files and per-user configuration |
| `/root` | Administrator's home directory | Not the same as `/`; usually restricted |
| `/media` | Removable-media mounts | USB storage mounted by desktop tools |
| `/mnt` | Conventional temporary/manual mount location | `/mnt/data`, `/mnt/backup` (examples) |
| `/opt` | Optional add-on software | Vendor- or app-specific installation trees |
| `/proc` | Kernel-provided process and system information | `/proc/self`, `/proc/cpuinfo`, `/proc/meminfo` |
| `/sys` | Kernel device and subsystem interface | `/sys/class`, `/sys/devices` |
| `/run` | Data needed while the system is running | PID files, sockets, transient service state |
| `/srv` | Data provided by services | Optional service content; conventions vary |
| `/tmp` | Temporary working files | Not dependable long-term storage |
| `/usr` | Most packaged user-space software | Commands, libraries, shared resources |
| `/var` | Variable/persistent system and service data | Logs, databases, caches, queues |

The table describes **common roles**, not an exhaustive inventory. Other directories such as `/lost+found`, `/efi`, or `/snap` are filesystem- or distribution-dependent.

## 4. Where programs and libraries live: `/usr`, `/bin`, `/sbin`, `/lib`, `/opt`

`/usr` is a large software hierarchy. Despite its name, it is **not** where individual users' home folders live.

```text
/usr/
├── bin/        most packaged executable commands
├── sbin/       many administration commands (layout varies)
├── lib/        libraries and package support files
├── libexec/    helper executables on systems that use it
├── share/      architecture-independent resources, manuals, locales
└── local/      software installed locally by the administrator
    ├── bin/
    ├── lib/
    └── share/
```

A **binary/executable** is code that can be run, while a **shared library** supplies functionality loaded by programs (for example, a `.so` file). Data in `/usr/share` can include manual pages, icons, fonts, and locale resources. A program installed with the distribution's package manager generally integrates with the distribution's established layout; a locally compiled program is often installed under `/usr/local`.

`/opt` is another conventional home for add-on software, often kept under an application-specific directory such as `/opt/vendor-app/`. It is not interchangeable with `/var/lib`, which is meant for changing application state.

### Why `/bin` may point to `/usr/bin`

The old conceptual split was **essential** tools in `/bin` and other packaged tools in `/usr/bin`. Many contemporary distributions use a **merged-`/usr` layout**, where `/bin`, `/sbin`, and sometimes `/lib*` are symbolic links into the corresponding `/usr` paths. The historic names remain for compatibility.

<img src="images/0304-merged_usr.png" alt="Legacy command paths and a merged-usr layout" width="675">

Inspect instead of assuming:

```bash
command -v ls        # find how the shell resolves ls
ls -ld /bin /sbin /usr/bin
readlink /bin         # show a stored symlink target, if /bin is a symlink
```

**Don't assume** that `command -v` always prints `/usr/bin/...`: `PATH`, shells, builtins, aliases, and system configuration can affect resolution. `type -a ls` is helpful in Bash when multiple forms are available.

## 5. Configuration vs state vs logs vs temporary data

One of the most useful habits in Linux administration is to ask: **Is this a program, a configuration file, durable state, a log, or transient data?** Their ideal locations differ.

| Question | Likely place | Example (illustrative) |
| --- | --- | --- |
| What program runs? | `/usr/bin`, `/usr/sbin`, `/usr/local/bin`, or `/opt/...` | `/usr/bin/exampled` |
| How is it configured for this host? | `/etc` | `/etc/exampled/config.conf` |
| Where is its durable service state? | `/var/lib` | `/var/lib/exampled/` |
| Where are its log files? | `/var/log` | `/var/log/exampled/` |
| Where is its cache? | `/var/cache` | `/var/cache/exampled/` |
| Where is its current runtime socket/PID? | `/run` | `/run/exampled/` |
| Where are transient scratch files? | `/tmp` | `/tmp/example-123` |
| Where is a user's personal configuration? | Home directory | `~/.config/exampled/` |

<img src="images/0305-service_file_placement.png" alt="A single service can use many different directories" width="675">

### Important distinctions

- **`/etc`** contains host-specific *system configuration*. Reading it is often allowed; changing it normally requires elevated privileges. Many services have a dedicated subdirectory there. `/etc/os-release` describes distribution information (on some systems it is a symlink).
- **`/var/lib`** holds variable *state* that services may need after restarting. Not every database follows this convention: databases and container images often have configurable storage roots.
- **`/var/log`** traditionally holds log files, but logging may also go to the **systemd journal**, a container log system, or remote logging. File locations vary.
- **`/var/cache`** holds regenerable data; **`/var/spool`** holds queued work such as jobs or mail. Both change during operation, for different reasons.
- **`/run`** holds data about the *current boot*, often on a memory-backed filesystem. `/var/run` is frequently a symlink to `/run`. Data here is not meant to survive a reboot.
- **`/tmp`** is for short-lived scratch data and may be cleared at boot or by cleanup policy. **`/var/tmp`** is intended for temporary data retained between reboots (though it can still be cleaned later). Neither should be treated as a reliable personal archive.
- **`/home`** is for user-owned persistent data. Per-user application settings are commonly in hidden files such as `~/.bashrc` or under `~/.config`.

**Rule of thumb:** `configuration ≠ executable ≠ state ≠ log ≠ cache ≠ runtime file`. A service can use all of them at the same time.

## 6. Device and virtual directories: `/dev`, `/proc`, `/sys`

These directories look like normal paths, but many entries are **kernel interfaces**, not traditional files stored as bytes on an SSD.

<img src="images/0306-virtual_filesystems.png" alt="Ordinary storage, device nodes and kernel-provided virtual files" width="675">

### `/dev` — device interfaces

The `/dev` tree usually uses **devtmpfs** with dynamic device-node management (often helped by `udev`). Device nodes let programs perform operations on devices through file-like interfaces. Examples:

```bash
ls -l /dev/null /dev/zero /dev/tty
```

`/dev/null` discards bytes written to it and returns end-of-file when read. `/dev/zero` produces zero bytes when read. `/dev/tty` refers to the controlling terminal when one exists. Disk names such as `/dev/sda` or `/dev/nvme0n1` are hardware/environment-dependent; do not assume a particular one is present. **Do not write to disk device nodes for practice.**

### `/proc` — running-process and kernel view

Usually mounted as **procfs**; contents are generated by the kernel:

```bash
cat /proc/version
cat /proc/meminfo | head -n 5
ls /proc/self
```

Each numeric `/proc/<PID>/` directory exposes information about a process, subject to access restrictions. `/proc/self` resolves to the calling process's `/proc` directory. Many `ps`-style tools obtain process information from here. The precise set of entries varies by kernel and environment.

### `/sys` — devices, drivers, and kernel subsystems

Usually mounted as **sysfs** and structured around kernel objects:

```bash
ls /sys/class
ls /sys/devices | head
```

Some sysfs attributes support writes that modify kernel or device behavior. **For this lesson, only read them.**

> **Core distinction:** `/dev` presents device interfaces; `/proc` presents process/kernel information; `/sys` presents device/kernel-subsystem information. They are not simply three disk directories full of manually edited files.

## 7. Mount points: how different filesystems join one tree

A mount attaches a filesystem to a directory in the current filesystem namespace. Linux can place one filesystem at `/`, another at `/home`, a USB drive at `/media/...`, and virtual filesystems at `/proc` and `/sys`—yet all appear beneath the same `/`.

<img src="images/0307-mount_tree.png" alt="Multiple filesystems can be attached to one directory hierarchy" width="675">

For example, `/mnt/data/report.csv` might be stored on a second SSD, while `/home/alex/notes.txt` is on the root disk and `/proc/version` is supplied by the kernel.

Useful read-only inspection commands:

```bash
findmnt -T /              # filesystem containing /
findmnt -T "$HOME"        # filesystem containing your home directory
findmnt -T /proc          # mount used for /proc
lsblk -f                  # block devices, filesystem types, mountpoints
df -T / /proc /sys       # filesystem types and capacity (if supported)
```

`df -T` is common on GNU/Linux, but virtual filesystems do not behave like ordinary disk volumes. `findmnt -T` answers *which mounted filesystem contains this path?* whereas `lsblk` shows *block devices*; a network or kernel filesystem might have no corresponding local block device.

**Mounting over an existing directory hides its previous contents until the mounted filesystem is detached**; it does not erase them. A mount point and a symbolic link are different: the former joins filesystems, while the latter stores another pathname. Some process environments (such as containers) have distinct **mount namespaces**, so two processes can see different mount arrangements.

## 8. Other common locations

- **`/boot`**: boot-related assets, such as bootloader files, kernel images, and initramfs. EFI systems may have an EFI System Partition mounted at `/boot/efi`, `/efi`, or another path; layouts differ.
- **`/media` vs `/mnt`**: `/media` is usually used by desktop automounters for removable drives; `/mnt` is a conventional location for manual or temporary mounts. Neither name automatically mounts anything.
- **`/srv`**: data offered by a service (for example, website content), when a distribution or administrator chooses this convention. Another common web-root convention is `/var/www`.
- **`/root`**: home directory of the administrator account `root`. It is not a synonym for `/`, and normal users may not be able to list it.
- **`/lost+found`**: can appear on some ext-family filesystems for recovered/orphaned file data; it is not universal.

## 9. A realistic walkthrough: where did the app put its files?

Imagine an application installed by a package manager. A possible arrangement is:

```text
/usr/bin/exampled                  executable (program code)
/usr/lib/exampled/                 application-specific support libraries
/usr/share/exampled/               static resources
/etc/exampled/config.yml           system-wide configuration
/var/lib/exampled/state.db         durable state
/var/log/exampled/service.log      file-based logs, if used
/run/exampled/exampled.sock        socket for this boot
/home/alex/.config/exampled/       one user's configuration
```

These paths are **illustrative**, not claims that a program called `exampled` exists on your machine. The broader principle is that the same application often has code, host configuration, changing state, and user preferences in **different places**. This separation makes upgrades, backups, access controls, and diagnostics more manageable.

## 10. Practical lab — explore your own directory tree

**Safety:** run as a normal user. These commands inspect system directories but only create files under your home directory. Skip paths absent on your distribution; do not create missing top-level directories.

### Exercise A — establish your location and root

```bash
pwd
printf 'HOME=%s\n' "$HOME"
ls /
ls -ld / /home /root /tmp
```

**Investigate:** Which is the directory-tree root? Where is your own home? Does `ls -ld /root` expose its contents or only its directory metadata? Why do `/` and `/root` serve different purposes?

### Exercise B — prove absolute vs relative paths

Create a private lab tree (the commands are safe to rerun):

```bash
LAB="$HOME/linux-lessons/03-root-tree"
mkdir -p "$LAB/docs" "$LAB/projects"
printf 'Learning Linux\n' > "$LAB/docs/note.txt"
cd "$LAB/projects"
pwd
cat ../docs/note.txt
cat "$LAB/docs/note.txt"
ls .
ls ..
```

**Investigate:** Explain how `../docs/note.txt` reaches the file from `projects`. Why do both `cat` commands print the same text? What is `.` compared with `..`?

### Exercise C — locate a command and inspect merged `/usr`

```bash
command -v ls
ls -ld /bin /sbin /usr/bin
readlink /bin
```

**Investigate:** Is `/bin` a symlink on your host? What does `readlink` output (or why is it empty)? Where does `ls` resolve? If `ls` is an alias on your shell, compare `type -a ls` (Bash).

### Exercise D — contrast configuration, variable data and runtime data

```bash
cat /etc/os-release
ls -ld /etc /usr /var /var/log /var/lib /run /tmp /var/tmp
ls -l /var/run
```

**Investigate:** Why would a service keep configuration under `/etc` but a database under `/var/lib`? Which paths are transient? Is `/var/run` a symlink on this machine?

### Exercise E — inspect kernel and device interfaces

```bash
ls -l /dev/null /dev/zero
cat /proc/version
head -n 5 /proc/meminfo
ls /sys/class
```

**Investigate:** Which path exposes kernel version, which describes memory, and which contains device classes? Why are these not normal text files someone saved on the SSD? (Do not write into `/sys` or raw devices.)

### Exercise F — find filesystem boundaries

```bash
findmnt -T /
findmnt -T "$HOME"
findmnt -T /proc
findmnt -T /sys
lsblk -f
df -T / /proc /sys
```

**Investigate:** Are `/` and your home on the same filesystem? What types are used for `/proc` and `/sys`? Why might a filesystem appear in `findmnt` but not as a disk partition in `lsblk`?

### Exercise G — demonstrate a symbolic link without system changes

```bash
ln -s ../docs/note.txt "$LAB/projects/note-link.txt"
ls -l "$LAB/projects/note-link.txt"
cat "$LAB/projects/note-link.txt"
readlink "$LAB/projects/note-link.txt"
```

**Investigate:** Relative to which directory is `../docs/note.txt` interpreted? Does the symlink contain a second copy of the notes? Why is a symlink **not** a mount point? If the link already exists, skip creation or use another link name.

### Exercise H — decide where data should go

For each item, choose the conventional directory and explain *why*: **(1)** machine-wide server configuration, **(2)** user's private SSH configuration, **(3)** program executable installed by the OS, **(4)** service database that survives reboot, **(5)** cache that can be regenerated, **(6)** Unix socket used only while the service is running, **(7)** a USB drive mounted by the desktop, **(8)** process information from the kernel.

<details>
<summary>Check your reasoning (open after attempting)</summary>

1. `/etc/...`; 2. `~/.ssh/...`; 3. typically `/usr/bin` or `/usr/sbin`; 4. commonly `/var/lib/...`; 5. `/var/cache/...`; 6. `/run/...`; 7. often `/media/...` (or `/run/media/...` on some desktops); 8. `/proc/...`. Other arrangements exist, but explain what they imply.

</details>

## 11. Misconceptions to avoid

| Misconception | Correction |
| --- | --- |
| `/root` is the root of everything | `/` is the tree root; `/root` is an account home |
| `/usr` holds users' personal documents | Users' files normally live in home directories |
| `/bin` is always a separate physical directory | It may be a symlink to `/usr/bin` |
| Everything under `/` is on one disk | Separate filesystems and pseudo-filesystems can be mounted beneath `/` |
| Everything that looks like a file occupies SSD blocks | `/proc`, `/sys`, and device interfaces can be dynamically backed by the kernel |
| `/tmp` is safe for permanent notes | Temporary content is subject to cleanup |
| `ls` will show everything by default | Hidden dotfiles need `ls -a` (or similar) |
| A directory's name determines permission | Access is controlled by ownership, mode bits, ACLs and other policy |

## 12. Quick reference and self-check

| Command | What it answers |
| --- | --- |
| `pwd` | Where am I? |
| `ls /` | What's immediately below the root directory? |
| `ls -ld /path` | What is this directory entry itself (rather than its children)? |
| `ls -la ~/` | Show home entries including dotfiles |
| `cd ..`, `cd ~`, `cd /` | Parent, home, tree root |
| `cat /etc/os-release` | Which Linux distribution is this? |
| `command -v ls` | How does my shell resolve `ls`? |
| `readlink /bin` | What path is stored in this symlink, if any? |
| `readlink -f /bin` | What's the canonicalized existing target path? |
| `stat /etc/os-release` | Show filesystem object metadata |
| `findmnt -T /proc` | Which mounted filesystem contains this pathname? |
| `lsblk -f` | Which block devices/filesystem signatures are visible? |
| `df -T / /proc /sys` | What filesystem types back these paths? |

**Self-check (answer without looking):**

1. Why can `/home` and `/proc` both be below `/` yet represent entirely different backing mechanisms?
2. What changes when you run `cd ..`? What changes when you type an absolute path?
3. Why should an application's executable not normally be stored with its frequently modified database?
4. What are `/usr/local` and `/opt` for, and how do they differ from `/var/lib`?
5. Why might `ls -ld /bin` show an `l` at the start of its mode string?
6. What is the difference between `findmnt -T /some/path` and `lsblk -f`?
7. What would you inspect first to find host configuration, logs, runtime sockets, and process metadata?

**Completion criterion:** You can classify a Linux pathname by purpose, verify that classification using commands, and explain when a path crosses into a different filesystem or virtual kernel interface.
