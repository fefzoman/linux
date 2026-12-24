# Curriculum review ledger

This is a maintainer record, not a second student syllabus. The [course index](index.html) is the entry point. Lesson filename prefixes match the numbering in the index and the table below. A classroom-ready reading path and a runtime-verified lab are different things; this ledger records both independently.

## Findings and priority

| Priority | Beginner or engineering failure | This pass |
| --- | --- | --- |
| Critical | A learner could copy a file-writing lab into an old, shared, or unintended directory if setup failed or reused a path. | Fresh workspaces in the overview, filesystem, process, and service labs; guarded setup in the architecture examples. Preserve known outputs and remove only named scratch files. |
| Critical | The local HTTP lab waited a fixed time then queried a port even if its server failed to start. An unrelated listener could look like success. | Observe foreground startup before querying; use a scratch file, loopback, and no proxy. Observe both HTTP 404 and TCP refusal. |
| Major | The first lesson assumed the learner knew where to run a command. The shell lesson mixed foundational practice with exercises requiring later chapters. | Add an environment checkpoint and hardware/library/service distinctions; declare the core shell lab order and mark later-dependent labs as return visits. |
| Major | Reading about a mechanism did not always let the learner predict a failure: unlinked-but-open files, fork return paths, allocation versus residency, and loader versus permission failures. | Add a live descriptor experiment and connect process, memory, storage, and executable mechanisms to symptoms. |
| Major | Production explanations used good isolated cases but left jumps from containers to quotas, and from detecting failure to preserving yesterday's output. | Connect namespace, runtime, and cgroup behavior; add the staged publication experiment and data-workload interpretations. |
| Minor | Legacy filenames and optional-track positioning made the next lesson or the fastest route unclear. | Align filename prefixes with lesson numbers, update incoming links without changing section IDs, and make optional routes explicit. |
| Enhancement | Some advanced labs are evidence exercises, not demonstrations of live Linux behavior. | Keep them safe and usable offline; label synthetic evidence and distinguish it from measured behavior. Add a disposable Linux lab pass before claiming full validation. |

## Dependency map and second simulation

The left-hand prerequisites are the knowledge the learner brings; the right-hand checkpoint is what they should be able to infer or demonstrate next. Optional forward links give deeper reading, not a required dependency.

| Lesson | Entry knowledge | Exit checkpoint / review outcome |
| --- | --- | --- |
| 01 Linux fundamentals | None; use a Linux VM or supplied machine | Identify kernel and distro, get a normal Bash session, trace a command across the user/kernel boundary. New start section closes the terminal/host gap; the detailed boot path remains a preview. |
| 02 Shell and text | 01: commands, paths, processes | Predict arguments and redirections, form a pipeline, distinguish no match from failure, and see where an exported variable goes. Core Labs 1–12 run in order. Optional follow-ups are linked from Lessons 06 (permissions) and 10 (networking); legacy lab anchors remain valid. |
| 03 Filesystems | 01–02: paths, redirection, file commands | Predict what a link or mount changes and why an open descriptor outlives the last name. Fresh lab distinguishes lookup failure from end-of-file on an open descriptor. |
| 04 Root tree | 03: names and mounts | Locate executable, configuration, variable state, logs and virtual evidence without confusing a pathname with a storage device. Preserve the existing path-walk lab. |
| 05 Processes | 02–04: pipelines, paths, and virtual directories | Explain fork return paths, exec identity, wait, task state, resident memory, and open-file limits. Use the existing lifecycle lab; the Python example is optional. |
| 06 Permissions | 04–05: pathname walk and process identity | Explain access from credentials, requested operation, ancestor traversal, and target mode/ACL; use a non-root lab user so denial is observable. |
| 07 Packages | 01, 04, 06: distro, file roles and privileges | Predict what a package transaction changes and use the right manager to identify ownership; keep installation/removal off shared hosts. |
| 08 Storage (optional lab) | 03: block-backed filesystems and mounts | Distinguish partition layout, filesystem identity, mount and backup. Image exercise needs Linux tools, not a spare device. |
| 09 Boot and services | 04–06: paths, processes and credentials | Distinguish boot phases, unit activation, running state and journal evidence. Confirm PID 1 first; unit-file lab stages rather than installs. |
| 10 Networking | 05, 09: processes and service evidence | Differentiate DNS, route, listener, TCP, TLS and HTTP. Use a controlled loopback endpoint to compare success, an application error, and absence of a listener before trying external DNS. |
| 11 Network services | 06, 09, 10: access, services and sockets | Separate persistent config from live state and SSH authentication from file access. A second transfer dry run reveals what a repeat copy would change. |
| 12 Virtualization | 03, 05, 10: mounts, signals and network views | Predict sharing of kernels, files, loopback and PID views; explain why a wrapper changes shutdown. Desktop topics need a matching session and are optional. |
| 13 Source build | 02, 05, 07: shell, process execution, installed software | Build a supplied program, change a dependency, and separate compile, link and loader failures. No C authoring needed for this lab. |
| 14 File I/O in C | 03, 05, 13 and basic C | Explain short transfers, open-file position, readiness and durability; compare copied bytes and test a failing output descriptor. |
| 15 Processes/threads in C | 05, 14 and basic C | Explain why condition checks belong under a mutex and why a signal or wakeup need not mean the desired state is true. |
| 16 IPC in C | 10, 14–15 and basic C | Use a local socket pair to distinguish data readiness and EOF, then connect this to a listening server and terminal job control. |
| 17 Systems capstone | 02, 05–06, 09–10, 12; C not required | Infer which layer broke a report using status, credentials, latency and cgroup evidence. Deliberately reproduce an empty report and preserve a known-good output when retrying fails. |
| 18 Profiling | 17: known-good result and scope | Compare elapsed and CPU time on equal outputs; choose an on- or off-CPU measurement before reasoning about stacks. |
| 19 Capacity | 18: timing and repeatable output | Distinguish a small benchmark from a capacity claim; pick the last tested load meeting both error and latency thresholds. |
| 20 Resource performance | 17, 19: cgroups and comparable windows | Separate quota, host contention and storage wait; reason about Spark group memory and Kafka page cache without conflating them with heap size. |
| 21 Production networking | 10–11, 20: request path and slow-window evidence | Match edge and upstream evidence; distinguish refused connection from an exceeded upstream deadline. Loopback success is not an emulated proxy. |
| 22 Fleet automation | 06, 21: local credentials and failed upstream | Separate identity lookup, authentication, authorization and a rollout gate; stop on the canary's startup fault. |
| 23 Storage operations | 08 (restore section), 11 and 22 | Separate redundancy, snapshots and independent backup; verify the recovered artifact before restoring service. The local example does not emulate an array or NFS server. |
| 24 Monitoring | 21, 23: request IDs and recovered artifact | Weight failures by requests, track report freshness separately from HTTP success, and avoid treating missing data as success. |
| 25 Platform operations | 12, 20, 24: containers, resource scope and alerts | Justify a go/no-go decision with startup, readiness, error, freshness and recovery evidence; avoid treating requests as limits. |

The architecture route is independent after shell comfort and basic Python: **A1** representation and native layout → **A2** instructions, control flow and calls → **A3** locality, caches and memory topology → **A4** translation, faults and residency → **A5** kernel entry, switching and synchronized updates → **A6** device I/O, cached reads and boot. A1–A3 and A5 also use a C compiler for native observations. Each already states objectives and setup; this pass keeps it optional and fixes workspace guards rather than requiring this route before Linux Lesson 01.

The command inventory is a reference and practice companion, not a sequence. Route text and structured-data practice and shell scripting after 02; file navigation, manipulation and archives after 02–04; monitoring after 05 and 17; permissions/SSH after 06/11; devices after 08; processes/services after 05/09; networking after 10; tracing and profiling after 17/18. Modern alternatives depend on the corresponding original topic. Installed tools, local data, and platform-specific options still vary.

## Reference checks and next pass

Used the supplied books as depth benchmarks: Ward for the boot-to-user-space progression, Kerrisk and Weiss for the process/filesystem interfaces, Gregg for baselines and test questions, and Nemeth et al. for administration and operations coverage. Checked tables of contents and selected passages where available, not entire books. The PDFs are local reference material, not course dependencies. The lessons link directly to Linux man-pages, kernel cgroup/pressure documentation, and Kubernetes resource semantics for the expanded mechanisms.

Next: run the Linux-only path as a normal user in a disposable systemd VM; include the package branches, Linux-specific process and storage tools, cgroup-v2 and container observations, and negative cases for service startup and permissions. Then run an observed first-time learner session instead of treating this editorial simulation as user testing. Add learner evidence and remaining terminology gaps here rather than marking every lesson complete from an edit.

## Verification for this pass

- Static pass: parsed all 80 HTML pages, checked 1,733 local URL targets, 1,024 accessibility ID references, and eight embedded JSON specs; ran `bash -n` on 417 Bash blocks. Checked all 60 local Markdown links in the README and ledger, and opened Lesson 01 in headless Chrome to confirm the setup section and navigation were present. This was not an accessibility interaction or visual regression suite. No repository build or mandatory test suite was present.
- Ran the portable portions on arm64 macOS: scratch writes/cleanup, hard and symbolic links and an open unlinked file (without Linux `findmnt`), core shell examples (BSD `xargs` adaptation), report-script success and failure with unusual paths, native C labs 13–16, portable A1–A6 experiments, report self-test/profiling/benchmark/restore and log analysis, staged report publication, and loopback HTTP success, 404, and refusal (without Linux `ss`). The optional A5 trace initially failed because `strace` was absent; the portable block passed after moving tracing into a separate optional instruction.
- Linux-only exercises, real production evidence, and continuous novice usability were not verified. Docker had no running daemon and VirtualBox listed no usable Linux guest. Command syntax and documentation checks do not validate kernel behavior, permissions, instrumentation, package manager branches, service startup, or container enforcement.
