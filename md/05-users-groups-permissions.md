# Lesson 05 — Linux Users, Groups, and Permissions

> **Goal:** Understand **who** a Linux process acts as, **how** ownership is recorded, and **why** access to a file or directory succeeds or fails. Finish by inspecting and safely changing permissions in your own home directory.
>
> **Prerequisites:** Basic Linux paths, directories, processes, and a terminal. **Environment:** Linux; no `sudo` required for exercises. Some optional tools (`namei`, `getfacl`) may not be installed.

## 1. The big picture: identity + resource + operation

Linux is a multi-user operating system. Access is not decided by the human-readable username alone. Each process carries credentials (user and group identities), and filesystem objects carry ownership and permission metadata. When a process attempts an operation, the kernel checks whether its credentials permit that operation **at that location**.

<img src="images/0501-access_decision.png" alt="How an access check works" width="675">

Example: Alice runs `cat /srv/project/report.txt`. `cat` executes as a process with Alice's credentials. Linux resolves every directory in the path, checks that Alice can traverse them, and then checks whether her process can **read** the file. A file may be readable but still inaccessible if a parent directory blocks traversal.

**Distinguish four concepts:** an *account* identifies a user, a *process* acts with credentials, an *inode* records the file's owner/group/mode, and a *pathname* determines how the process reaches that inode. Other mechanisms (ACLs, capabilities, security modules, filesystem/mount settings) can impose additional rules.

## 2. Users, UIDs, groups, and GIDs

A **UID (user ID)** is a numeric identity; a **GID (group ID)** is a numeric group identity. Names such as `alice` and `developers` are human-readable representations resolved by the system. A user normally has a **primary group** and zero or more **supplementary groups**.

```bash
whoami        # name associated with your effective user identity
id            # UID, primary GID, and supplementary groups
id -u         # numeric effective UID
id -g         # numeric effective primary GID
id -G         # numeric group IDs
id -nG        # group names
```

Illustrative output:

```text
uid=1000(alice) gid=1000(alice) groups=1000(alice),1002(developers)
```

Alice is identified by UID `1000`, with primary GID `1000`; she also belongs to `developers` (GID `1002`). A file with group owner `developers` may grant her group-based access, provided neither the owner rule nor an applicable ACL changes the result.

### Account information vs running process credentials

| Concept | Stored or held where? | Why it matters |
|---|---|---|
| Account name / UID | Identity database (local or network) | Converts names to numeric IDs |
| Primary group / supplementary groups | Account/group database; applied to login session | Defines possible group memberships |
| Real UID/GID | Process credentials | Usually original invoking identity |
| Effective UID/GID | Process credentials | Commonly used for authorization checks |
| Supplementary group set | Process credentials | Used for group permission matching |
| Owner UID/GID | File inode metadata | Compared against process credentials |

A running session's group list does not necessarily update instantly when an administrator changes group membership; a new login/session may be needed. For basic learning, `id` shows the identities used by your current shell.

### Where user and group information comes from

<img src="images/0502-identity_sources.png" alt="Account and identity sources" width="675">

| Path or component | Purpose |
|---|---|
| `/etc/passwd` | Account name, UID, primary GID, home path, login shell; **not normally password hashes** |
| `/etc/group` | Group name, GID, explicitly listed group members |
| `/etc/shadow` | Restricted password-hash and password-aging information for local accounts |
| NSS / `getent` | Resolves account information from configured sources (local files, directory services, etc.) |
| PAM | Framework commonly used during authentication/session setup, distinct from file authorization |

A sample `/etc/passwd` entry:

```text
alice:x:1000:1000:Alice:/home/alice:/bin/bash
```

Fields are `name:password-placeholder:UID:GID:comment:home:shell`. The `x` does **not** contain a plaintext password. Inspect safely:

```bash
getent passwd "$(id -un)"
getent group "$(id -gn)"
```

**Root and privilege:** UID `0` is the traditional superuser, which has extensive powers. `sudo` runs commands with privileges allowed by local policy; it does not mean every user may run every command. Linux also has fine-grained **capabilities**, so privilege is more nuanced than simply “root or not root.” You will not need elevated privileges in this lesson.

## 3. Ownership and permissions on a file

Run:

```bash
ls -l /etc/passwd
stat /etc/passwd
```

Illustrative `ls -l` entry:

```text
-rw-r----- 1 alice project 42 Oct 1 10:00 note.txt
```

<img src="images/0503-permission_string.png" alt="Dissecting ls -l" width="675">

Read it left to right: **type** (`-` regular file; `d` directory; `l` symlink), **nine permission characters** (owner, group, others), **hard-link count**, **owner**, **group**, **size**, **timestamp**, **name**. Extra suffixes such as `+` can indicate an ACL; other security indicators vary by system.

The three permission classes are:

| Class | Display | Example `rw-r-----` |
|---|---|---|
| **u** = user/owner | Characters 2–4 | `rw-`: owner can read and write |
| **g** = owning group | Characters 5–7 | `r--`: group may read |
| **o** = others | Characters 8–10 | `---`: everyone else denied |

The three permission bits are **r** (read), **w** (write), and **x** (execute). Their meaning depends on whether the inode represents a file or directory; see §5.

### How Linux chooses the permission class

<img src="images/0504-class_selection.png" alt="Owner, group and other selection" width="675">

For the *basic permission bits*, the decision is **not** “try owner, then group, then other until one allows access.” Instead:

1. If the process's relevant UID matches the file owner, the **owner** bits apply.
2. Otherwise, if a relevant process GID matches the file's group, the **group** bits apply.
3. Otherwise, the **other** bits apply.

**Classes are not cumulative.** If Alice owns a file but its owner bits deny read, she cannot rely on broader `group` or `other` bits for that same file. POSIX ACLs extend this simple three-class model (discussed later). A process with elevated privilege can sometimes bypass ordinary DAC checks, subject to other controls.

## 4. Symbolic and numeric `chmod`

The owner (or an appropriately privileged process) can generally change a file's mode with `chmod`.

**Symbolic syntax:** `chmod [u|g|o|a][+|-|=][r|w|x] FILE`.

```bash
chmod u+rw note.txt      # add owner read and write
chmod g+r note.txt       # add group read
chmod o-rwx note.txt     # remove all other bits
chmod u=rw,g=r,o= note.txt  # set exactly rw-r-----
```

**Numeric syntax:** each class gets one octal digit, with `r=4`, `w=2`, `x=1`.

| Digit | Bits | Meaning on regular file |
|---|---|---|
| `0` | `---` | No access |
| `1` | `--x` | Execute only |
| `2` | `-w-` | Write only |
| `3` | `-wx` | Write and execute |
| `4` | `r--` | Read only |
| `5` | `r-x` | Read and execute |
| `6` | `rw-` | Read and write |
| `7` | `rwx` | Read, write, execute |

Examples:

```bash
chmod 600 secret.txt     # rw-------
chmod 640 report.txt     # rw-r-----
chmod 644 readme.txt     # rw-r--r--
chmod 700 private_dir    # rwx------
chmod 755 script.sh      # rwxr-xr-x
```

**Do not automatically use `777`.** It grants write permission to everyone and commonly creates unnecessary security risk. Also avoid blanket recursive changes such as `chmod -R 777 /path`.

## 5. Directory permissions: the important difference

A directory is a mapping of **entry names to filesystem objects**. Its bits control the name lookup and mutation operations, not just the contents of files inside it.

| Bit | On a regular file | On a directory |
|---|---|---|
| `r` | Read file contents | Read/list entry names (e.g., `ls names`) |
| `w` | Modify file contents | Add, remove, rename entries **with traversal permission** |
| `x` | Execute as a program (subject to file format and other checks) | **Search/traverse** the directory; resolve a known entry name |

<img src="images/0505-directory_traversal.png" alt="File permissions versus directory permissions" width="675">

A few non-obvious consequences:

- A directory with `--x` but no `r` can allow access to **known filenames**, assuming permissions elsewhere allow it, without permitting a name listing.
- A directory with `r--` but no `x` can expose entry names but prevent normal traversal and metadata access through those names.
- Accessing `/home/alice/project/data.txt` requires `x` on **each** directory in the path (including `/`, `/home`, `/home/alice`, `/home/alice/project`).
- Deleting or renaming a file normally depends mainly on `w+x` on its parent directory, **not** whether the file's own mode has `w`. Sticky directories, mount rules, ACLs, and filesystem attributes can add restrictions.

```bash
ls -ld / /home "$HOME" /tmp   # inspect directory itself
namei -l "$HOME/somefile"     # if installed: inspect each path component
```

### A file can be readable but unreachable

Suppose `report.txt` has `644`, but `/home/alice/private` has `700`. Bob cannot open `/home/alice/private/report.txt` despite the file's `other` read bit: he cannot traverse the private directory. Diagnosing `Permission denied` requires looking at the **whole path**, not only the final file.

## 6. Default modes and `umask`

New objects receive permission bits based on the **mode requested by the creating program**, then filtered by the process's `umask` (and potentially ACL rules). Common programs request `666` for new regular files (no executable bits by default) and `777` for new directories.

**Important formula:** `result = requested_mode & ~umask`, evaluated bitwise. This is **not generally ordinary arithmetic subtraction**.

<img src="images/0506-umask.png" alt="How umask filters requested bits" width="675">

With a typical `umask 022`:

| New object | Requested | Mask | Typical result |
|---|---:|---:|---:|
| Regular file | `666` | `022` | `644` (`rw-r--r--`) |
| Directory | `777` | `022` | `755` (`rwxr-xr-x`) |

With `umask 077`, typical results are `600` and `700`. A process can request a more restrictive mode than `666` or `777`, and default ACLs can change the result. `umask` affects **future creation**, not existing files. A shell's umask is inherited by processes it starts unless changed.

```bash
umask       # current mask
umask -S    # symbolic display in many shells
```

## 7. Ownership: `chown`, `chgrp`, and the primary group

An inode stores an owner UID and owning GID. Changing permissions (`chmod`) is different from changing ownership:

```bash
chown alice report.txt          # change owner (usually needs privilege)
chown alice:project report.txt  # change owner and group
chgrp project report.txt        # change owning group, if permitted
```

Ordinary users generally cannot arbitrarily change a file's owner. On Linux they may change the group of a file they own to a group they belong to, subject to filesystem and security policy. New files typically receive the creating process's filesystem group ID; directories with the **setgid** bit can instead cause new entries to inherit the directory's group.

**Practical scenario:** In a shared application folder, a group `project` owns the files and the directory is setgid so newly created files inherit `project`. The *group mode* or ACL still determines whether collaborators can read/write them; setgid alone does not guarantee group write access.

## 8. Special permission bits: setuid, setgid, sticky

Beyond ordinary `rwx`, Unix-style filesystems provide three special bits.

<img src="images/0507-special_bits.png" alt="Special mode bits illustrated" width="675">

| Bit | Typical location | Effect | Mode display |
|---|---|---|---|
| **setuid** (`4xxx`) | Executable file | On supported executions, changes effective UID to the file owner | `s`/`S` in owner execute place |
| **setgid** (`2xxx`) | Executable or directory | Executable: changes effective GID under applicable rules; directory: new children normally inherit its group | `s`/`S` in group execute place |
| **sticky** (`1xxx`) | Shared writable directory | Restricts removal/rename of entries to authorized owners or privileged processes | `t`/`T` in other execute place |

Example: `drwxrwxrwt` corresponds to a shared writable directory with the sticky bit (`1777`), as `/tmp` commonly is. The sticky bit prevents unrelated users from deleting each other's entries even though the directory is writable to all.

Uppercase `S` or `T` means the corresponding execute/search bit is absent. Setuid/setgid on executable files have security implications and can be ignored or restricted in some contexts (e.g., `nosuid` mounts); do not practice making privileged executables in this lesson.

A safe personal directory experiment:

```bash
mkdir team-dir
chmod g+s team-dir
ls -ld team-dir
```

## 9. ACLs: access beyond owner/group/other

The traditional mode model has only one owner, one owning group, and one `other` class. **POSIX Access Control Lists (ACLs)** can allow named users or groups different access rights without changing the file's owner.

<img src="images/0508-acl_mask.png" alt="ACL and effective mask" width="675">

For instance, a file could give `alice` read/write, the `project` group read, and explicitly give `bob` read. ACLs can include a **mask** that limits the effective permissions of named users, named groups, and the owning group. The owner and other entries are not limited by that ACL mask.

```bash
getfacl report.txt                   # inspect ACL, when installed
setfacl -m u:bob:r-- report.txt     # illustrative: grant named user read
setfacl -m u:bob:- report.txt       # illustrative: remove their read/write/execute
setfacl -x u:bob report.txt         # illustrative: remove the named entry
```

Commands involving `bob` are **examples**, not practice instructions: that user may not exist on your system. Modifying the ACL mask or using `chmod` can change ACL effective permissions unexpectedly. **Default ACLs** on directories can influence permissions inherited by new children. Some systems or filesystems lack POSIX ACL support or these utilities.

## 10. Process credentials and access beyond `rwx`

A program's ability to read a file is tied to the credentials of the **running process**, not to the name of its executable. A web server, shell, and scheduled task might execute the same binary with different users and therefore different access. `sudo` changes the execution context according to configured rules; it does not modify a file's permissions.

Examples of additional restrictions to remember:

- **Mount options:** a read-only mount blocks writes even if a file is mode `777`; `noexec` and `nosuid` affect execution-related behavior.
- **SELinux or AppArmor:** security policy can deny access beyond traditional mode bits.
- **Filesystem ACLs and attributes:** named entries, immutability, and similar features may impose restrictions.
- **Path permissions:** missing `x` on a parent directory blocks pathname resolution.
- **Container/user namespaces:** numeric identities and privilege boundaries can be mapped or restricted.

Do not treat permissive `chmod` as a universal fix for `Permission denied`. Check the specific operation and where the denial occurs.

## 11. Accounts and groups in real administration

Users aren't necessarily humans. Services commonly run under **dedicated service accounts** (for example, a database process may run under a database-specific UID). Giving each service a separate identity limits accidental access to unrelated files. The process's UID/GID—not the name of the application—determines its ordinary filesystem privileges.

Common administrative commands (reference only; **do not run** in this lesson):

```bash
sudo useradd -m analyst       # create a local account and home directory
sudo passwd analyst           # set/change local password
sudo groupadd analytics       # create a group
sudo usermod -aG analytics analyst  # append a supplementary group
sudo userdel analyst          # delete account; options affect home removal
```

The `-a` in `usermod -aG` matters: using `-G` without `-a` can replace the user's supplementary group list. Actual administrative tooling and defaults vary across distributions; Debian-based systems also provide `adduser` wrappers. Check existing accounts with `getent passwd` and `getent group` rather than assuming only local text files are used.

### Authentication, authorization, and escalation are different

- **Authentication:** establish who you are (e.g. password or SSH public-key authentication).
- **Authorization:** decide whether the authenticated process is allowed to perform an operation (e.g. directory `x`, file `r`, ACL, security policy).
- **Privilege escalation:** run a specific operation with additional authority (e.g. `sudo` if permitted by policy).

`sudo` policies are frequently defined through `/etc/sudoers` and `/etc/sudoers.d/`. These are not file permissions on your target file; they govern *who may execute which commands as which identity*. Administrators should edit sudoers rules with `visudo` rather than blindly overwriting policy files.

## 12. Three practical situations

### Situation A — A shared project directory

Suppose `alice` and `bob` are members of group `project`. A project directory can be owned by `alice:project`, grant group members traversal and modification, and have the setgid bit to keep new content in the group:

```bash
# Administrator-configured example, not a practice task:
# chgrp project /srv/team
# chmod 2770 /srv/team
# ls -ld /srv/team
# drwxrws--- alice project /srv/team
```

The leading `2` enables setgid on the directory. New items generally inherit group `project`, but their *permissions* still depend on how they were created, umask, and possibly default ACLs. If members need group write access to new files, a suitable group-friendly umask or default ACL is also necessary. Every parent directory must also be traversable by intended users.

### Situation B — SSH private keys

Your SSH client and server commonly enforce restrictions above normal filesystem DAC checks. A typical secure setup is:

```text
~/.ssh/                 700    owner-only access
~/.ssh/id_ed25519       600    private key; never share
~/.ssh/authorized_keys  600    authorized public-key list (server side)
```

These modes are common safe defaults, not universal requirements for every SSH implementation. Public keys such as `id_ed25519.pub` are not secret. Making a private key world-readable is unsafe; some SSH clients reject overly permissive private-key files.

### Situation C — A container or service cannot write a volume

The container process might run as UID `1001`, while a bind-mounted host directory is owned by UID `1000` and mode `700`. Even if the usernames appear similar, numeric IDs and ID mapping matter. Check the container's effective UID/GIDs, the host object's owner/group, mount flags, and any container-specific security settings. Prefer a deliberate UID/group mapping or targeted filesystem permissions over `chmod 777`.

### Symbolic links and access checks

A symbolic link has its own inode and stores a target pathname. When opening the target, Linux follows the link and checks **the target and every traversed directory**, not typically the displayed `lrwxrwxrwx` mode of the symlink itself. Removing a symlink normally removes the link's directory entry, not the target file. Link handling can additionally be restricted in security-sensitive directories.

## 13. Troubleshooting access: a repeatable method

<img src="images/0509-troubleshooting.png" alt="Permission denied troubleshooting" width="675">

1. **Identify the operation.** Are you reading the file, writing to it, executing it, creating a file, or deleting an entry?
2. **Find the identity.** `id`, `whoami`; if a service fails, inspect the *service process's* user/group, not just yours.
3. **Inspect every ancestor directory.** `namei -l /path/to/file` (if installed) or `ls -ld` components; check directory traversal (`x`).
4. **Inspect the target.** `ls -l`, `stat` for owner/GID/mode; apply the relevant permission class.
5. **Inspect additional controls.** `getfacl`, mounts via `findmnt`, and, when applicable, SELinux/AppArmor diagnostics.
6. **Make the smallest justified change.** Prefer correct ownership, group membership, directory modes, or targeted ACLs to broad `chmod 777`.

Useful Linux commands:

```bash
id
ls -ld /path/to/dir
ls -l /path/to/file
stat -c '%A %a UID=%u GID=%g %n' /path/to/file
namei -l /path/to/file               # optional
getfacl /path/to/file                # optional
findmnt -T /path/to/file
```

---

# Hands-on practice — safe experiments

**Rules:** Work as an ordinary user. Use **only a fresh directory you own** under your home directory. Do not use `sudo` or recursively change permissions on existing system directories. Run commands in the **same shell** unless noted. Expected failure messages are part of learning.

## Exercise 1 — Map your identity

```bash
whoami
id
id -u; id -g; id -G
getent passwd "$(id -un)"
getent group "$(id -gn)"
```

**Observe:** Find your UID, primary GID, supplementary groups, home directory, and login shell. Why can a group display show membership that is not spelled out beside your username in `/etc/group`? (Hint: the primary GID is stored with the account.)

## Exercise 2 — Read real permission strings

```bash
ls -l /etc/passwd
ls -ld / "$HOME" /tmp
stat -c '%A %a %U:%G %n' /etc/passwd "$HOME" /tmp
```

**Predict and explain:** Which entries are files or directories? Is `/` the same as `/root`? If `/tmp` shows `t`, explain what it changes. Do not attempt to edit any of these paths.

## Exercise 3 — Prepare your isolated laboratory

```bash
lab="$(mktemp -d "$HOME/linux-permissions-XXXXXX")"
cd "$lab" || exit 1
printf 'Learning permissions\n' > note.txt
mkdir private-dir
printf 'known name\n' > private-dir/known.txt
printf 'Lab path: %s\n' "$lab"
ls -ld . private-dir
ls -l note.txt private-dir/known.txt
```

**Why `mktemp -d`?** It creates a fresh directory and avoids overwriting an existing practice folder. The new directory is normally private to your account; keep `lab` available in the same shell. `> note.txt` creates or truncates the file; only perform it in your lab.

## Exercise 4 — Translate symbolic and numeric modes

Before each command, predict the resulting mode:

```bash
chmod 600 note.txt
ls -l note.txt
chmod g+r note.txt
ls -l note.txt
chmod g-r note.txt
ls -l note.txt
chmod u=rw,g=r,o= note.txt
stat -c '%A %a %n' note.txt
```

**Explain:** Why doesn't `g+r` mean every Linux user can read the file? Does access for another user also depend on traversing your lab directory?

## Exercise 5 — Test denied file reads

```bash
chmod 000 note.txt
cat note.txt           # expected: Permission denied for an ordinary user
chmod 600 note.txt     # restore owner read/write
cat note.txt
```

**Question:** Did the file disappear when the mode became `000`? Could an appropriately privileged process access it? Why is mode different from ownership?

## Exercise 6 — Read vs traverse on directories

```bash
chmod 300 private-dir                 # owner: write + traverse, but not list
ls private-dir                        # expected: Permission denied
cat private-dir/known.txt            # expected: succeeds by known name
chmod 700 private-dir                 # restore normal owner access
ls private-dir
```

**Explain:** How can you open `known.txt` without being allowed to list `private-dir`? This demonstrates the distinction between `r` and `x` on directories.

## Exercise 7 — Delete a read-only file

```bash
printf 'temporary\n' > deletable.txt
chmod 400 deletable.txt
ls -l deletable.txt
rm -f deletable.txt
ls -l deletable.txt                   # expected: No such file
```

**Explain:** Why was the deletion allowed even without the file's `w` bit? Which object's permissions mattered? The sticky-bit case is an important exception.

## Exercise 8 — Observe how umask works

Use a **subshell** so the changed umask does not affect your login shell:

```bash
(
  umask 077
  umask
  : > restricted.txt
  mkdir restricted-dir
  stat -c '%A %a %n' restricted.txt restricted-dir
)
```

**Expected for typical tools without a default ACL:** file `600`, directory `700`. Compare with the existing lab objects. Why are execute bits absent from a newly created ordinary file?

## Exercise 9 — Observe directory setgid inheritance

```bash
mkdir team-dir
chmod g+s team-dir
mkdir team-dir/subdir
printf 'shared group example\n' > team-dir/item.txt
ls -ld team-dir team-dir/subdir
ls -l team-dir/item.txt
```

**Observe:** `team-dir` shows `s` or `S` in the group execute position; new child objects commonly inherit its group. Does this automatically grant group members write access? No: inspect the group bits and effective umask/ACL.

## Exercise 10 — Diagnose access using the full path

```bash
stat -c '%A %a %n' . note.txt
if command -v namei >/dev/null 2>&1; then namei -l "$lab/private-dir/known.txt"; fi
if command -v getfacl >/dev/null 2>&1; then getfacl note.txt; fi
findmnt -T "$lab"
```

**Explain:** Which filesystem hosts the lab? Can an inaccessible ancestor stop a read despite `644` on the file? What is the difference between an ACL grant and an ordinary owning-group permission?

### Optional cleanup

**Only if you have confirmed that the printed `lab` path is the disposable directory created by Exercise 3:**

```bash
cd "$HOME" || exit 1
printf 'Lab to remove: %s\n' "$lab"
# After checking that path, you may run:
# rm -r -- "$lab"
```

The cleanup is intentionally commented out to prevent accidental deletion. Never paste a generic `rm -rf` command into a shell without checking its target.

---

## Self-check: reason about permissions

1. A process has UID `1000` and groups `1000,1002`. A file is owned by UID `3000`, GID `1002`, mode `640`. Can it read? Write?
2. Alice **owns** a file with mode `004`. Can her ordinary unprivileged process read it via the `other` class?
3. A file is `644`, but its parent directory is `700`, owned by a different user. Can you open the file by pathname?
4. What is the difference between `chmod 640 file` and `chgrp project file`?
5. Why can you remove a read-only file from a writable directory, but not necessarily from `/tmp` when someone else owns it?
6. With requested mode `666` and umask `027`, what mode results (assuming no default ACL)? What about requested `777`?
7. Why can `chmod 777` fail to solve a write problem on a read-only filesystem?
8. Why can a newly created file inherit a project's group but still be unwritable by that group?
9. Why might `ls -l` alone be insufficient to determine access when ACLs are present?
10. What credentials should you inspect when a systemd service gets `Permission denied` while your interactive shell works?

<details>
<summary>Answer key (expand after attempting)</summary>

1. Group class applies because GID `1002` matches; `r--` allows read, not write, assuming traversal and no other controls.
2. **No.** Owner class is selected first; `---` denies owner access. Classes are not added together.
3. **No**, unless additional privilege or other exceptional controls apply; the caller needs execute/search permission on every ancestor.
4. `chmod` changes mode bits; `chgrp` changes group ownership. Either can affect who is authorized, in different ways.
5. Removing a name changes its parent directory; sticky directories restrict removal/rename to appropriate owners or privileged callers.
6. `666 & ~027 = 640`; `777 & ~027 = 750`.
7. The mount is read-only regardless of DAC mode; access checks have multiple layers.
8. Group inheritance and group write permission are separate; umask or ACL may remove `w`.
9. ACLs can add named-user/group permissions and a mask; inspect with `getfacl` when supported.
10. Inspect the service process's UID/GID/supplementary groups and the entire path, not only your own shell's `id`.

</details>

## Command reference

| Command | Purpose |
|---|---|
| `whoami`, `id`, `groups` | Inspect process user/group identity |
| `getent passwd NAME`, `getent group NAME` | Query resolved account/group records |
| `ls -l`, `ls -ld`, `stat` | Inspect file or directory metadata |
| `chmod MODE FILE` | Modify permission and special-mode bits |
| `chown OWNER[:GROUP] FILE`, `chgrp GROUP FILE` | Change ownership when permitted |
| `umask`, `umask 077` | Inspect/change default creation mask for process and children |
| `getfacl`, `setfacl` | Read/edit POSIX ACLs, when available |
| `namei -l PATH` | Diagnose pathname components and modes, when available |
| `findmnt -T PATH` | Identify the mounted filesystem containing a path |
| `mktemp -d TEMPLATE` | Create a fresh temporary directory |
| `sudo` | Run authorized commands with configured privilege (not needed here) |

## Five rules to remember

1. **The process's credentials are checked against the filesystem object's ownership and access rules.**
2. **Owner, group, and other modes are alternatives—not a union of permissions.**
3. **Directories need `x` for traversal; deletion primarily concerns the parent directory.**
4. **`umask` filters initial permissions; it does not retroactively change existing objects.**
5. **A `Permission denied` diagnosis must include parent paths, ACLs, and other system policy—not just `chmod`.**

**Next logical lesson:** file descriptors, pipes, and I/O redirection; then users/services and systemd security boundaries.
