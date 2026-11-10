# Linux Lesson: Filesystems, Inodes, Links, and Mount Points

> **Goal:** Understand how Linux turns storage blocks into files, identifies files independently of names, follows links, and combines many filesystems into one directory tree.


## 1. The big picture: what is a filesystem?

A **filesystem** is the set of rules and data structures used to **organize, store, locate, retrieve, and manage files**. A disk/SSD exposes addressable storage blocks; those blocks have no inherent filenames, directories, ownership, permissions, or file sizes. The filesystem supplies those abstractions.

<img src="images/0201-filesystem_stack.png" alt="Linux storage and filesystem layers" width="675">

*Figure 1 — Applications use VFS; local, virtual, and network filesystems follow different backends.*

A directory tree such as `/home/user/documents/report.pdf` is represented internally by structures including:

| Structure | Role |
|---|---|
| **Superblock** | Filesystem identity, geometry, and state. |
| **Directory entries** | Map names such as `hello.txt` to inode numbers. |
| **Inodes** | Metadata and references/mappings to file data. |
| **Data blocks** | File contents (and some filesystem structures). |
| **Allocation metadata** | Tracks free/used inodes and/or storage space. |

**Example — creating then reading a file:**

```bash
echo "Hello Linux" > /home/user/hello.txt
cat /home/user/hello.txt
```

Conceptually, Linux resolves `/home/user`, allocates an inode if the file is new, adds a directory entry, allocates/writes data blocks as necessary, and updates inode/allocation metadata. On reading, it resolves the pathname to an inode and obtains the data; it may use the **page cache** instead of rereading the physical device.

### Common filesystem types

| Type | Typical use / distinguishing feature |
|---|---|
| **ext4** | General-purpose Linux; mature, journaling. |
| **XFS** | Scalable server and large-file workloads. |
| **Btrfs** | Snapshots, checksums. |
| **ZFS** | Storage pools, integrity, snapshots. |
| **FAT32** | USB media, broad compatibility. |
| **exFAT** | Large files on cross-platform removable drives. |
| **tmpfs** | Memory-backed temporary/runtime storage. |
| **procfs** (`/proc`) | Virtual kernel/process information, not ordinary disk files. |
| **sysfs** (`/sys`) | Virtual kernel device/subsystem information. |
| **NFS** | Files located on a remote network system. |

## 2. Inodes: what identifies a file?

An **inode (index node)** is a filesystem data structure describing a file or directory. A **filename is not stored in the inode**: it lives in a directory entry that maps the name to an inode number.

<img src="images/0202-directory_inode_data.png" alt="Directory entry points to inode which maps data blocks" width="675">

*Figure 2 — Filename lookup, inode metadata, and stored contents are distinct.*

An inode normally records the **file type** (regular file/directory/symlink), **size**, **UID/GID owner and group**, **permissions**, **timestamps** (access, modification, inode change), **hard-link count**, and **references to data** (e.g., extents/block mappings). Its exact on-disk layout varies by filesystem. The data itself is ordinarily elsewhere.

**Inode numbers are unique within a filesystem, not globally.** Two unrelated files on two filesystems can both have inode `12345`.

Inspect an inode:

```bash
ls -i hello.txt           # inode number
stat hello.txt            # inode, links, size, UID/GID, permissions, times, etc.
df -i                     # inode capacity/usage where applicable
```

For example, `ls -i` could show `12345 hello.txt`; `stat` might show `Inode: 12345`, `Links: 1`, `Size: 12`, `Access: (0644/-rw-r--r--)`, `Uid: 1000`, `Gid: 1000`. On filesystems with fixed inode pools, it is possible to run out of inodes even when free disk space remains.

### Inode vs file descriptor

| | Inode | File descriptor (FD) |
|---|---|---|
| What? | Filesystem object's metadata/identity within one filesystem | Number referring to an open file in one process |
| Scope | Filesystem | Process |
| Example | `12345` | `3` |
| Lifetime | Until the filesystem object is reclaimed | Until the process closes it (or exits) |

```c
int fd = open("hello.txt", O_RDONLY); // e.g. fd == 3
```

The process's FD refers through kernel open-file structures to the underlying file/inode. The FD is **not** the inode number.

<img src="images/0203-open_file_lifecycle.png" alt="Process file descriptor, kernel file object and inode" width="675">

*Figure 6 — Unlinking removes a name, not necessarily an open file.*

## 3. Hard links and symbolic links

### Hard link: a second name for the *same inode*

```bash
echo "Hello" > original.txt
ln original.txt copy.txt
ls -i original.txt copy.txt
# Both names may show inode 12345
```

<img src="images/0204-hard_link.png" alt="Two hard links share one inode" width="675">

*Figure 3 — Multiple hard-link names reference the same inode.*

Both names access the same data. Editing through either name affects what the other reads. Removing one name does not remove the content while another hard link remains. `cp original.txt copy2.txt`, by contrast, normally creates a **different** inode.

When `rm original.txt` is run, Linux **unlinks** that directory entry and decrements the inode's hard-link count. The inode/data are reclaimable when the **last hard link is gone and no process still holds the file open**. Thus a deleted log can still occupy space until a process closes its FD.

### Symbolic link (symlink): a separate inode storing a *path*

```bash
echo "Hello Linux" > original.txt
ln -s original.txt shortcut.txt
cat shortcut.txt             # Hello Linux
ls -l shortcut.txt          # lrwxrwxrwx ... shortcut.txt -> original.txt
readlink shortcut.txt       # original.txt (stored target)
readlink -f shortcut.txt    # resolved/normalized absolute path
```

<img src="images/0205-symbolic_link.png" alt="Symbolic link stores a target path and has its own inode" width="675">

*Figure 4 — Symlink path resolution and the broken-link case.*

The initial `l` in `ls -l` means **symbolic link**; `->` displays its target. In this example, a reported symlink size of **12** means its pathname `original.txt` is 12 bytes long. `readlink -f` resolves links and path components; missing-target behavior differs from plain `readlink`.

If you run `rm original.txt`, `shortcut.txt` remains but becomes a **dangling/broken link**; `cat shortcut.txt` fails with *No such file or directory*. Recreating a file at `original.txt` makes it work again. Removing `shortcut.txt` alone does not delete `original.txt`.

**Relative vs absolute target:**

```bash
ln -s /home/user/data.txt absolute-link
ln -s ../data.txt relative-link
```

Relative targets are resolved **relative to the directory containing the symlink**, not the working directory of the process accessing it. They are useful when relocating an entire project tree; absolute paths are tied to a fixed location.

| Property | Hard link (`ln`) | Symlink (`ln -s`) |
|---|---|---|
| Inode | Same inode as target | Its own inode |
| Points to | The same filesystem object | A pathname |
| Can cross filesystems | No | Yes |
| Can point to directories | Normally restricted | Yes |
| Original name removed/renamed | Continues to work | May become broken |

**Typical symlink uses:** executable aliases, shared-library names, configuration references, and deployments. For example, `/opt/myapp/current -> releases/v2.0/` allows switching the active release by changing a link.

## 4. Partitions, filesystems, and mount points

Linux has **one pathname tree rooted at `/`** rather than separate Windows-style drive letters. A **mount point** is the directory where a filesystem is attached to that tree. Mounting does **not** move or copy files; it exposes an existing filesystem under a path.

<img src="images/0206-mount_points.png" alt="Partitions and filesystems mounted into one Linux tree" width="675">

*Figure 5 — Two partitions mounted at two different directories in one namespace.*

- **Storage device:** physical/logical source of blocks (`/dev/sdb`).
- **Partition:** a region on a device (`/dev/sdb1`).
- **Filesystem:** an organization/format for files (e.g., ext4).
- **Mount point:** the directory at which Linux presents the filesystem (`/mnt/data`).

A filesystem need not live on a partition: whole devices, logical volumes, image files, network mounts, and memory-backed/virtual filesystems also exist.

### Mount and unmount

```bash
lsblk -f                         # block devices, filesystem types, UUIDs, mounts
sudo mkdir -p /mnt/data          # create a mount directory
sudo mount /dev/sdb1 /mnt/data   # attach filesystem
ls /mnt/data                     # view the second filesystem's files
sudo umount /mnt/data            # detach it (umount, not unmount)
```

If `/mnt/data/old.txt` existed **before** the mount, mounting a filesystem there **temporarily hides** that underlying file. It reappears after unmounting; mounting did not delete it.

Typical mounts include `/` (main filesystem), `/boot/efi` (EFI files), `/home` (user data), `/mnt/backup` (backup storage), `/proc` (procfs), `/sys` (sysfs), and `/run` (often tmpfs).

### Inspect mounts and capacity

```bash
findmnt                     # filesystem/mount hierarchy
findmnt -T /home/user/file  # find filesystem containing a path
findmnt -T .                # filesystem containing current directory
df -Th                      # disk capacity and filesystem type
df -i                       # inode usage
```

**Persistent configuration:** `/etc/fstab` describes filesystems to mount automatically or with `mount`:

```fstab
UUID=bbbb  /mnt/data  ext4  defaults,nofail  0  2
```

UUID identifies the filesystem independently of changeable device names.

### Mount point vs symlink

| Mount point | Symbolic link |
|---|---|
| Attaches a filesystem into the directory hierarchy | Redirects pathname resolution to another path |
| Established with `mount` | Created with `ln -s` |
| Directory used as attachment point; mounted root has its own inode | Symlink is itself a file with its own inode |

For example, `ln -s /mnt/data /home/user/data-link` creates an alias for the path but **does not** create another mount.

## 5. VFS: why the same commands work everywhere

The **Virtual Filesystem (VFS)** layer gives Linux programs a common API regardless of the underlying implementation: ext4, XFS, NFS, procfs, etc.

```c
int fd = open("/home/user/file.txt", O_RDONLY);
read(fd, buffer, 100);
close(fd);
```

The same calls work across supported filesystem types because VFS handles pathname resolution and dispatches operations to the appropriate filesystem. Virtual files such as `/proc/cpuinfo` report kernel information rather than ordinary stored bytes:

```bash
cat /proc/cpuinfo
```

## 6. Quick mental model and practice

```text
SSD/device → [partition or other backing store] → filesystem
filesystem → directory entry (name → inode) → metadata + data
hard link → another name for that same inode
symlink → separate inode containing a pathname
mount → makes a filesystem accessible at a directory
VFS → common Linux interface across filesystem types
FD → process-local handle for an opened file
```

Try the following in a disposable directory:

```bash
mkdir -p /tmp/linux-fs-lesson && cd /tmp/linux-fs-lesson
echo 'Hello' > original.txt
ln original.txt hard.txt
ln -s original.txt soft.txt
ls -li original.txt hard.txt soft.txt
stat original.txt
readlink soft.txt
rm original.txt
cat hard.txt         # works: shared inode is still linked
cat soft.txt         # fails: target pathname is missing
findmnt -T .         # identify filesystem hosting this directory
```

**Remember:** *Storage supplies blocks; a filesystem creates file semantics; directory entries provide names; inodes describe objects; hard links share inodes; symlinks store paths; mounts join filesystem trees; VFS provides one API.*
