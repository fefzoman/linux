# Lesson 04 — Linux Processes: From Command to Running Program

> **Level:** Beginner → intermediate · **Platform:** Linux, Bash · **Prerequisites:** Linux overview, paths, and the `/proc` directory  
> **Goal:** Understand what the kernel actually manages when a program runs, and learn to observe and control those processes safely.

## Learning outcomes

By the end of this lesson, you should be able to explain **program vs process vs thread**, trace **fork → exec → exit → wait**, interpret PID/PPID and process states, distinguish **CPU time from elapsed time** and **VSZ from RSS**, use `/proc`, understand shell jobs and signals, and diagnose a process that is sleeping, stopped, using CPU, or has become a zombie.

---

## 1. What exactly is a process?

A **program** is executable instructions stored on disk (for example, `/usr/bin/sleep`). A **process** is a *running instance* of a program, represented and managed by the Linux kernel. The same executable may be used by hundreds of independent processes.

A process is **more than its executable code**. The kernel tracks its identity and execution context, which typically includes:

| Part | What it represents | How to inspect |
|---|---|---|
| PID / PPID | Process ID and parent process ID | `ps -o pid,ppid` |
| Credentials | UID, GID, capabilities and access rights | `ps -o user,group`, `/proc/PID/status` |
| Virtual memory | Mapped code, libraries, heap, stack, shared memory | `pmap PID` (if installed), `/proc/PID/maps` |
| File descriptors | Open files, pipes, sockets and terminal connections | `/proc/PID/fd/` |
| Working directory | Directory used to resolve relative paths | `/proc/PID/cwd` |
| Environment / arguments | Parameters received at launch | `/proc/PID/cmdline`, `/proc/PID/environ` (access-controlled) |
| Scheduling state | Whether it can run or is waiting | `ps -o stat`, `/proc/PID/status` |
| Threads | Execution paths within a process | `ps -L -p PID` |

<img src="images/0401-program_vs_process.png" alt="Program, process and kernel-managed resources" width="675">

**Program, process, thread, service — distinct concepts:**

- **Program:** executable code and data, stored in a file.
- **Process:** an executing program instance with its own identity and resources.
- **Thread:** a schedulable execution path inside a process. Threads in one process usually share an address space and open-file descriptor table, but have their own execution stacks and register state. Linux schedules threads as tasks.
- **Service / daemon:** a long-running background workload (often one or more processes), such as `sshd` or a database; `systemd` may supervise it.
- **Job:** a *shell* abstraction, commonly a command or pipeline. A single job can consist of multiple processes.

**Key distinction:** A shell command is not necessarily a new process: shell builtins such as `cd` normally execute in the shell itself. An external command such as `/usr/bin/sleep` ordinarily executes in a separate process.

## 2. How Linux starts a process: fork, exec and wait

For a typical external command, the shell performs a sequence conceptually like this:

1. **Parse the command:** expand arguments, resolve executable through `PATH`, set up redirections or pipes.
2. **Create a child:** commonly using `fork()` or a related creation mechanism. The child initially inherits much of its parent's execution context.
3. **Load a new program:** the child calls an `exec`-family function (ultimately `execve()`), replacing its program image with the requested executable. **Its PID does not change when `execve()` succeeds.**
4. **Run:** the scheduler gives the child CPU time as needed.
5. **Exit and reap:** the child ends with an exit status; its parent can call `wait()` / `waitpid()` (or use shell `wait`) to collect the status.

<img src="images/0402-fork_exec_wait.png" alt="Typical shell fork, exec and wait sequence" width="675">

**Important subtleties:**

- `fork()` creates a new process; `execve()` **does not** create another process. It replaces a process's address-space image.
- Linux normally uses **copy-on-write** after `fork()`: parent and child can initially share physical memory pages until one writes to a page, rather than immediately copying all memory.
- Processes inherit properties such as their working directory and often open file descriptors. Descriptors marked *close-on-exec* are closed during `exec`.
- Some shells optimize process creation, and libraries may use `posix_spawn()`; the diagram shows the common conceptual model, not a mandatory sequence of system calls for every command.
- Shell **exit status** is `0` for success by convention and nonzero for failure. Exit codes and signal termination need to be distinguished.

For example:

```bash
sleep 2
printf 'status=%s\n' "$?"    # usually status=0 after a normal sleep
```

`$?` must be read **immediately**: it changes after subsequent commands.

### Process inheritance versus persistent state

The child initially inherits environment variables, current working directory, and file descriptors, but changes to its own environment or working directory do **not** change the parent shell. This is why `cd` must normally be a shell builtin; an external `cd` process could not change the parent's current directory.

## 3. The process tree, PID 1, and process identity

Every process has a **PID** (within its PID namespace). A process created as a child has a **PPID** pointing to its current parent. The kernel may **reuse PID numbers** after processes disappear; PID alone is not a durable identifier over time.

<img src="images/0403-process_tree.png" alt="Linux process tree with child processes and PID 1" width="675">

On a conventional Linux system, **PID 1** is the init process, frequently `systemd`. It starts or supervises services and participates in reaping orphaned descendants. In a container, PID 1 may be a shell or application, because containers can have **separate PID namespaces**. A process may therefore have different PID values inside versus outside a container.

Inspect your system:

```bash
printf 'shell PID: %s\n' "$$"
ps -p "$$" -o pid,ppid,user,stat,comm,args
ps -p 1 -o pid,ppid,comm,args
ps -eo pid,ppid,comm --forest | head -35
```

`$$` refers to the Bash shell PID in a normal interactive Bash session; `ps` shows a snapshot, not a continuous view. `--forest` is a convenient display option in Linux `procps` implementations.

### Orphans and zombies are **not** the same

- **Orphan:** a living child whose parent terminates first. It is reparented to an appropriate reaper, such as PID 1 or a designated *subreaper*.
- **Zombie (`Z`):** a child that **already exited** but whose termination status has not yet been collected by its parent. It retains a small kernel process-table entry, **not** its normal executable memory.
- The parent reaps the zombie with `wait()` / `waitpid()`. If the parent exits, a reaper can adopt and reap it.
- Sending `SIGKILL` to a zombie does not help: the process is already dead. Investigate whether its parent is reaping children correctly.

## 4. Process states: what the `STAT` column means

A process does not use a CPU continuously from creation until exit. It may be runnable, waiting, stopped, or finished.

<img src="images/0404-process_states.png" alt="Important Linux process states and transitions" width="675">

| Code | Meaning | Typical situation |
|---|---|---|
| `R` | Running **or runnable** (waiting for CPU) | CPU work, ready task |
| `S` | Interruptible sleep | `sleep`, waiting for input or a socket |
| `D` | Uninterruptible sleep | Waiting for certain kernel I/O or synchronization operations |
| `T` | Stopped by job-control signal | Ctrl+Z or `SIGSTOP` |
| `t` | Stopped under tracing | Debugger / tracing stop |
| `Z` | Zombie | Child exited; parent has not reaped it |
| `I` | Idle kernel thread (on supported kernels) | Idle kernel worker |

`D` is **not a synonym for a broken disk**, despite the historical “disk sleep” label. A process in `D` generally cannot immediately react to ordinary signals until the relevant wait ends. Some `ps` displays also show extra modifiers after the state character:

| Modifier | Meaning |
|---|---|
| `+` | In the foreground process group of its controlling terminal |
| `s` | Session leader |
| `l` | Multithreaded (as reported by `ps`) |
| `<` / `N` | Higher / lower scheduling priority (nice-related) |

Example:

```bash
ps -p "$$" -o pid,ppid,stat,etime,time,comm
```

`STAT=S+` can describe a sleeping shell in the foreground. State values can change between measurements; observing `R` in a one-time `ps` call is not guaranteed, even for busy processes.

### Zombie process lifecycle

After exit, the child may briefly remain in `Z` until the parent retrieves its status. The parent's `wait` operation collects this status; the kernel then removes the zombie's remaining process entry. This is **why waiting matters** even when the program has finished executing.

## 5. Scheduler, CPU time, context switches, and priority

The **scheduler** decides which runnable tasks receive CPU time. On a single CPU core, multiple runnable threads take turns; on a multicore machine, they can execute simultaneously. Switching between runnable tasks is a **context switch**: the kernel saves/restores the execution state needed to continue a task.

<img src="images/0405-scheduler_cpu.png" alt="Tasks taking turns on CPU cores" width="675">

A task might consume almost no CPU while running for hours: for example, a server waiting for network requests. Contrast:

- **Elapsed time (`ETIME`)**: how long the process has existed.
- **CPU time (`TIME`)**: time the task accumulated executing on CPUs (often summed across its threads).
- **`%CPU`**: utilization estimate; definitions and averaging periods differ among tools. In some tools, a multithreaded process can exceed 100% when using multiple cores.

Linux uses scheduling policies. For ordinary time-sharing workloads, the **nice value** is a relative priority hint, commonly from **`-20` (favor scheduling) to `19` (less favored)**. Increasing a nice value is generally allowed for your own processes; decreasing it may require additional privileges. Nice is **not a hard CPU limit** or a reservation. Resource controls such as cgroups can also affect how much CPU a workload can consume.

```bash
ps -p "$$" -o pid,ni,pri,stat,etime,time,comm
# nice -n 10 some-command
```

**Performance diagnosis:** A process marked `S` is not necessarily slow or hung; it may be correctly waiting. A process with high `%CPU` might be productive, spinning, or doing expensive work. State + CPU + elapsed time + I/O context provide a better picture than any one number.

## 6. Process memory: virtual addresses, VSZ, RSS

Each ordinary user-space process sees a **virtual address space** that the kernel maps to physical pages or other backing (files, swapped pages, etc.). This provides isolation and enables shared libraries, copy-on-write, and memory-mapped files.

<img src="images/0406-process_memory.png" alt="Simplified virtual memory layout and physical RAM" width="675">

Common concepts:

- **Code / text:** executable instructions and mapped shared libraries.
- **Heap:** dynamically allocated memory; can grow as the program requests more.
- **Stack:** call frames and local data for a thread; each thread has its own stack.
- **Mapped regions:** shared libraries, mapped files and anonymous allocations.

Common `ps` memory columns:

| Metric | Meaning | Caveat |
|---|---|---|
| `VSZ` | Total mapped **virtual** address space in KiB | **Not** equivalent to physical RAM usage |
| `RSS` | Resident memory pages currently counted for the process, in KiB | Can include pages shared with other processes; totals double-count shared pages |
| `%MEM` | RSS divided by system physical memory (as `ps` computes it) | Not a measure of all resource usage |

```bash
ps -p "$$" -o pid,vsz,rss,%mem,comm
awk '/^(VmSize|VmRSS|Threads):/{print}' "/proc/$$/status"
```

RSS, VSZ, and even `VmRSS` are snapshots and may be imperfect for precise accounting. Tools such as `smem` or `/proc/PID/smaps_rollup` can help with shared-memory attribution, subject to permissions and availability.

## 7. File descriptors and pipes: a process's connections

A **file descriptor (FD)** is a small integer a process uses to refer to an open file, pipe, socket, or other kernel-managed open resource. The conventional initial descriptors are:

| FD | Stream | Typical destination |
|---|---|---|
| `0` | stdin | Terminal input |
| `1` | stdout | Terminal output |
| `2` | stderr | Terminal error output |

<img src="images/0407-file_descriptors.png" alt="Standard streams, redirection, and pipeline" width="675">

Shell redirections configure descriptors **before** launching an external program:

```bash
printf 'hello\n' > output.txt          # fd 1 -> file (overwrite)
ls /does-not-exist 2> errors.txt      # fd 2 -> file
printf 'alpha\nbeta\n' | grep beta   # stdout of one process -> stdin of another
```

A **pipe** transports bytes between processes; the commands on either side typically run concurrently. A pipeline is generally **one shell job, potentially several processes**. The pipeline's exit status is normally the last command's status unless options such as Bash `pipefail` change the rule.

Inspect descriptors safely:

```bash
ls -l "/proc/$$/fd"
readlink "/proc/$$/cwd"
```

When a process keeps a deleted file open, the pathname may disappear while the underlying data remains allocated until open references are gone. This explains why removing a large log file does not always immediately recover disk space.

## 8. Foreground jobs, background jobs, and terminal control

When you type `sleep 60`, the shell normally waits while that command is in the **foreground**. Add `&` to launch a background job and regain the prompt immediately:

```bash
sleep 60 &
demo_pid=$!           # PID of the last background job's last process
jobs -l               # job number(s), process(es), and status
ps -p "$demo_pid" -o pid,ppid,stat,comm
```

A **job ID** (for example `%1`) is local to the shell's job table. A **PID** is a kernel identifier within a PID namespace; **PGID** is the process group ID used for terminal job control. A pipeline may have several PIDs sharing a process group.

<img src="images/0408-jobs_and_signals.png" alt="Job control, terminal and process groups" width="675">

| Action | Typical interactive Bash control | Effect |
|---|---|---|
| Run in background | `command &` | Launch asynchronous job |
| List jobs | `jobs -l` | View jobs tracked by **this shell** |
| Suspend foreground | `Ctrl+Z` | Terminal sends `SIGTSTP` to foreground process group |
| Resume background | `bg %+` | Resume current stopped job |
| Bring to foreground | `fg %+` | Put current job in foreground |
| Interrupt foreground | `Ctrl+C` | Terminal sends `SIGINT` to foreground process group |

**Foreground ≠ running, and background ≠ sleeping.** Foreground/background describes how the shell and controlling terminal manage a job; `R/S/T/...` describes kernel scheduling state. Background processes can use substantial CPU.

## 9. Signals and shutdown behavior

A **signal** is an asynchronous notification to a process or thread. The `kill` command sends a signal; despite its name, it does **not** always terminate the process.

| Signal | Name | Default use / effect |
|---|---|---|
| `SIGTERM` (`15`) | Termination request | Default for `kill PID`; can be caught or handled |
| `SIGINT` (`2`) | Interrupt | Usually generated by Ctrl+C in terminal |
| `SIGTSTP` | Interactive stop | Typically generated by Ctrl+Z; can be handled |
| `SIGSTOP` | Force stop | Cannot be caught, ignored, or blocked |
| `SIGCONT` | Continue | Resume a stopped process |
| `SIGKILL` (`9`) | Force termination | Cannot be caught or ignored; no user-space cleanup handler |
| `SIGHUP` | Hangup | Historically terminal disconnect; some daemons use it for reload |
| `SIGCHLD` | Child state change | Notifies parent about child changes |

```bash
kill -TERM "$demo_pid"   # request graceful termination
kill -STOP "$demo_pid"   # pause (without terminating)
kill -CONT "$demo_pid"   # resume
# kill -KILL "$demo_pid" # last resort; no normal user-space cleanup
```

Use **TERM before KILL**. `SIGKILL` cannot be caught, but it is not guaranteed to make every task disappear *instantaneously* (for example, some kernel waits may delay completion). Stop only processes you own and intend to control.

A convention often seen in Bash is an exit status of **`128 + signal number`** when a job terminates from a signal (for example, `143` for `SIGTERM`); this is shell reporting behavior, not an explicit application exit code.

### `wait` is important

```bash
sleep 120 &
child=$!
kill -TERM "$child"
wait "$child"
result=$?            # may be 143 in Bash
printf 'wait status=%s\n' "$result"
```

The `wait` builtin can retrieve the status of a shell child/job. It cannot generally wait for an arbitrary unrelated process. For reliably managing a service's lifetime, a service manager or supervisor is usually a better tool than an ad-hoc background shell job.

## 10. Process inspection and troubleshooting

### Quick inspection commands

```bash
ps -eo pid,ppid,user,stat,ni,%cpu,%mem,rss,etime,comm --sort=-%cpu | head -15
ps -p 1 -o pid,ppid,args
top                        # press q to quit
pgrep -a sleep             # if pgrep is installed
```

`ps` is a **snapshot**; `top` repeatedly refreshes. `ps -eo` requests a selected set of columns for all visible processes. Do not assume that every process is visible inside a container or with `/proc` access restrictions.

### What `/proc/PID` exposes

`/proc` is a **virtual filesystem**: files here are generated by the kernel rather than saved as normal persistent disk files. Examples (replace `PID` with a real PID):

| Path | Information |
|---|---|
| `/proc/PID/status` | Readable identity, states, threads, memory summary |
| `/proc/PID/cmdline` | NUL-separated process arguments |
| `/proc/PID/cwd` | Symlink to current working directory |
| `/proc/PID/exe` | Symlink to executable (subject to permissions) |
| `/proc/PID/fd/` | Open file descriptors |
| `/proc/PID/maps` | Virtual memory mappings |
| `/proc/PID/task/` | Per-thread entries |
| `/proc/PID/stat` | Machine-oriented process counters |

**Security:** `/proc/PID/environ`, command-line arguments, and open descriptors may expose sensitive information. Treat them carefully; visibility depends on credentials, kernel configuration, and namespace boundaries.

### A practical diagnosis map

| Symptom | First thing to check | Likely direction |
|---|---|---|
| Process seems unresponsive | `ps -o stat,wchan:24 -p PID` | Sleeping, stopped, uninterruptible wait, or runnable? |
| CPU usage unexpectedly high | `top -p PID`, `ps -o %cpu,time` | Busy threads, loop, workload pressure |
| Disk space not recovered after deletion | `/proc/PID/fd/` (if process known), `lsof +L1` (optional) | Deleted file still open |
| Unexpected process disappearance | Exit status, app logs, system journal | Signal, error, crash, out-of-memory event |
| Zombies accumulate | `ps -eo pid,ppid,stat,comm` | Parent not reaping children |
| High memory number | Compare `RSS` vs `VSZ`; mappings | Mapped vs resident pages; shared memory |
| Background job vanished on logout | Shell/session behavior; supervisor | Consider `systemd --user`, system service, or other supervisor |

For managed services on a systemd machine:

```bash
systemctl status sshd       # service name can differ; may require permissions
systemctl --user list-units --type=service --no-pager
```

Not every Linux environment has systemd, and commands may fail in stripped-down containers. **Service**, **process**, and **shell job** describe different management layers.

### End-to-end example: trace one shell command mentally

Consider a real log-filtering command:

```bash
grep 'ERROR' application.log > errors.log &
filter_pid=$!
```

| Stage | What happens |
|---|---|
| 1. Shell parsing | Bash recognizes `grep`, its arguments, output redirection `>`, and `&`. |
| 2. File preparation | The output file is opened (created or truncated) and will become stdout (`FD 1`) for the command. |
| 3. Child launch | Bash arranges for an external `grep` process, typically with fork/spawn then exec. `$!` records the asynchronous job's PID. |
| 4. File access | `grep` opens `application.log`; the kernel checks access permissions and supplies data through file-descriptor operations. |
| 5. Scheduling | The process alternates between CPU work and waiting for data, depending on caching and I/O. |
| 6. Completion | `grep` exits with a status: for GNU grep, `0` means a match, `1` means no match, and `2` generally means an error. |
| 7. Reaping | The shell can call `wait "$filter_pid"` to retrieve the job's status. |

The kernel doesn't understand “filter log messages” as a special operation. It manages **process creation, CPU scheduling, permissions, memory mappings, open file descriptors and exit reporting**; `grep` implements the actual filtering logic in user space.

If you later run a service (for example, a database or an HTTP server), the underlying mechanisms are the same. The major difference is usually **lifetime and supervision**: a service manager may restart the process, capture its output, limit its resources with cgroups, and send a termination signal during shutdown.

---

# Hands-on lab — observe real Linux processes

> **Safety and setup:** Use an ordinary account in an interactive **Bash shell on Linux**. All examples are intended to inspect your system or control a `sleep` process that **you** start. Keep commands for one exercise in the same shell so variables and job IDs are preserved. Expected PIDs, PPIDs and state codes vary. Do not run these examples with `sudo`.

## Exercise 1 — Identify the current shell and PID 1

```bash
printf 'shell PID=%s\n' "$$"
ps -p "$$" -o pid,ppid,user,stat,etime,comm,args
ps -p 1 -o pid,ppid,comm,args
```

**Observe:** Which process started your shell? Is PID 1 `systemd`, a container entrypoint, or something else? Why can these answers differ?

## Exercise 2 — Observe child creation and the parent relationship

```bash
sleep 180 &
demo_pid=$!
printf 'shell=%s  child=%s\n' "$$" "$demo_pid"
ps -p "$demo_pid" -o pid,ppid,stat,etime,comm
jobs -l
```

**Observe:** Does the child's `PPID` equal your shell's `PID`? Is the child sleeping (`S`)? Why did the prompt immediately return? Leave this `sleep` running until Exercises 3 and 4.

## Exercise 3 — Read process information from `/proc`

```bash
cat "/proc/$demo_pid/status" | head -22
readlink "/proc/$demo_pid/exe"
readlink "/proc/$demo_pid/cwd"
ls -l "/proc/$demo_pid/fd"
ps -p "$demo_pid" -o pid,stat,vsz,rss,etime,time,comm
```

**Observe:** Find `Name`, `State`, `Pid`, `PPid`, `Threads`, `VmSize`, and `VmRSS`. Why does `ETIME` increase while accumulated CPU `TIME` stays almost unchanged?

## Exercise 4 — Stop, resume, terminate and reap **your** child

```bash
kill -STOP "$demo_pid"
ps -p "$demo_pid" -o pid,stat,comm   # expect a T state
kill -CONT "$demo_pid"
ps -p "$demo_pid" -o pid,stat,comm   # usually S again
kill -TERM "$demo_pid"
wait "$demo_pid"
result=$?
printf 'wait result=%s\n' "$result"
ps -p "$demo_pid" -o pid,stat,comm   # should no longer show this child
```

**Observe:** Which signals changed the state without exiting? Which caused exit? Why can a `wait` result be nonzero here? `ps` may race with a short-lived state transition.

## Exercise 5 — Interactive job control (run commands separately)

```bash
sleep 90
```

While `sleep` is in the foreground: press **Ctrl+Z**, then:

```bash
jobs -l
bg %+
jobs -l
fg %+
```

Once it returns to the foreground, press **Ctrl+C**. Then run `jobs`.

**Observe:** What changed when you pressed Ctrl+Z compared with Ctrl+C? Can a job be both *background* and *running*? Why do `fg` and `bg` take shell job IDs rather than requiring a PID?

## Exercise 6 — Exit codes and the previous command's status

```bash
true
printf 'true=%s\n' "$?"
false
printf 'false=%s\n' "$?"
ls /path-that-does-not-exist 2>/dev/null
code=$?
printf 'failed ls=%s\n' "$code"
```

**Observe:** Why must you capture `$?` before running another command? Why is every nonzero exit status not necessarily a signal-related failure?

## Exercise 7 — Lower the scheduling priority of your own process

```bash
nice -n 10 sleep 120 &
low_pid=$!
ps -p "$low_pid" -o pid,ni,pri,stat,comm
kill -TERM "$low_pid"
wait "$low_pid" 2>/dev/null || true
```

**Observe:** Is `NI` higher than your shell's? Does a larger nice value indicate stronger or weaker preference to receive CPU time? Does a sleeping program demonstrate a meaningful CPU-performance difference? (No.)

## Exercise 8 — See stdin, stdout, stderr and a pipeline

```bash
mkdir -p "$HOME/linux-processes-lab"
cd "$HOME/linux-processes-lab"
printf 'alpha\nbeta\ngamma\n' > input.txt
grep beta < input.txt > matches.txt
ls /file-that-does-not-exist 2> errors.txt
cat matches.txt
cat errors.txt
printf 'a\nb\n' | grep b
```

**Observe:** Which streams were redirected in each example? Why does a pipeline connect processes rather than simply concatenate commands? The files you created remain in `~/linux-processes-lab` until you choose to remove them.

## Exercise 9 — Compare a process snapshot with an updating view

```bash
ps -eo pid,ppid,stat,%cpu,%mem,etime,comm --sort=-%cpu | head -12
top
```

Press `q` to leave `top`. **Observe:** Why can the order and utilization values differ? What is the difference between elapsed time and CPU time?

## Exercise 10 — Optional: demonstrate child waiting from Python

Requires `python3` and runs only a harmless `sleep` process:

```bash
python3 - <<'PY'
import os
import subprocess

print("parent PID:", os.getpid())
child = subprocess.Popen(["sleep", "2"])
print("child PID:", child.pid)
status = child.wait()
print("child exit code:", status)
PY
```

**Observe:** Which Python call starts the child, and which waits for it? Why is the child PID different from the Python interpreter's PID? `subprocess` may use different underlying spawn mechanisms; the observable parent/child and wait relationship still applies.

---

## Common misconceptions

1. **"One program = one process."** An executable can have multiple simultaneous processes; each can have several threads.
2. **"`exec()` creates a new PID."** No: successful `execve()` replaces the program image without changing the PID.
3. **"A sleeping process uses CPU."** It may consume almost none while waiting; it remains a live process.
4. **"Foreground = running; background = sleeping."** These refer to different concepts.
5. **"VSZ equals RAM consumption."** Virtual mappings are not the same as resident physical pages.
6. **"`kill` always kills immediately."** Default `SIGTERM` is a request; SIGKILL has stronger semantics but cleanup and kernel waits matter.
7. **"A zombie is stuck executing."** A zombie has already exited; its parent must reap it.
8. **"Every Linux PID 1 is systemd."** Minimal systems and PID namespaces may have a different PID 1.
9. **"Each command in a pipeline is one shell job and one process."** A job may contain multiple processes.

## Self-assessment

Try answering without the lesson:

1. Why is `cd /tmp` usually a shell builtin instead of an independent executable?
2. Which operation creates a child and which replaces its executable image? Does `exec` change PID?
3. How do `PID`, `PPID`, and `PGID` differ?
4. What is the difference between `R`, `S`, `D`, `T`, and `Z`?
5. Can a 2 GB `VSZ` process use much less than 2 GB of RAM? Explain.
6. Why can a process's `ETIME` increase while `TIME` barely changes?
7. What happens to a child when its parent exits? What is a zombie?
8. What is the behavioral difference between `SIGTERM`, `SIGSTOP`, `SIGCONT`, and `SIGKILL`?
9. What do file descriptors `0`, `1`, and `2` conventionally mean?
10. Why can Ctrl+C affect an entire pipeline rather than just the last process?

<details>
<summary>Concise answer key (expand after attempting the questions)</summary>

1. An external program cannot change the parent shell's working directory.
2. `fork` (or related spawn mechanisms) creates; `execve` replaces the image while preserving PID.
3. PID identifies process, PPID its parent, PGID the job-control process group.
4. Runnable/running, interruptible wait, uninterruptible wait, stopped, exited but not reaped.
5. Yes; virtual address space is not equivalent to resident physical memory.
6. It exists but spends most time sleeping or waiting, rather than running on CPU.
7. A live orphan is adopted by a reaper; a zombie exited but waits for status collection.
8. Request graceful termination; force stop; resume; force termination without user-space handler.
9. Standard input, standard output, standard error.
10. The terminal sends SIGINT to the foreground **process group**.

</details>

## Command reference

| Command / syntax | Use |
|---|---|
| `ps -p PID -o pid,ppid,stat,comm` | Inspect a chosen process |
| `ps -eo ... --sort=-%cpu` | Display selected columns for all visible processes |
| `top` | Updating process and CPU view (`q` quits) |
| `pgrep -a name` | Find processes by name and show command lines, if installed |
| `pstree -p` | Show hierarchy, if installed |
| `$$` / `$!` / `$?` | Bash shell PID / most recent async-job PID / most recent exit status |
| `command &` / `jobs -l` | Start background job / inspect shell jobs |
| `fg %+` / `bg %+` | Resume current shell job foreground / background |
| `kill -TERM PID` | Request termination |
| `kill -STOP PID` / `kill -CONT PID` | Pause / resume a process |
| `wait PID` | Collect exit status of a child of this shell |
| `nice -n 10 command` | Start an ordinary program with lower scheduling preference |
| `ls -l /proc/PID/fd` | Inspect open descriptors subject to access permissions |
| `cat /proc/PID/status` | Read process status from procfs |
| `systemctl status SERVICE` | Inspect a systemd-managed service, if applicable |

## Next steps and authoritative references

This lesson builds on **Lesson 01 (Linux overview)** and **Lesson 03 (root directory tree)**. A natural follow-up is **process I/O and Linux permissions**, then **signals, systemd services, cgroups, and namespaces** in greater depth.

- Linux man-pages: [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html), [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html)
- Linux man-pages: [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html), [proc_pid_stat(5)](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html)
- GNU Bash: [Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html), [Job Control Builtins](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Builtins.html)

**One-sentence mental model:** A Linux process is a kernel-managed execution context, created and scheduled independently, with identity, memory, file descriptors, parentage, and a lifecycle that the shell and other supervisors can observe and control.
