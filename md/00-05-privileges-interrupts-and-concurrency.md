# 00.5 — CPU Privileges, Interrupts & Concurrency

A program can calculate any number it likes, but it cannot simply write that number into the machine’s page-table control register. Hardware privilege makes this boundary enforceable. It also lets the operating system interrupt a program that never volunteers to stop.

## Objectives and prerequisites

Complete [00.4](00-04-memory-addressing-and-virtual-memory.md). You will trace a syscall and timer interrupt separately, identify what a context switch preserves, construct and repair a lost update, and distinguish atomicity from memory ordering. Labs use Python 3 and, for native concurrency, C11 plus POSIX threads on Linux/macOS, x86-64 or ARM64.

## Protection domains and controlled entry

![User execution enters kernel handlers through a syscall, fault or timer interrupt; a handler can resume the same thread or the scheduler can select another saved context.](images/0005-kernel-entry.png)

Hardware distinguishes execution **privilege levels**. Ordinary Linux applications use user mode; kernel code uses a more privileged mode. x86 commonly uses ring 3 and ring 0 respectively. ARM64 commonly uses exception level EL0 for applications and EL1 for the kernel; virtualization can add further levels. These are different architectural designs implementing related protection goals.

Privileged instructions control sensitive state, such as translation configuration and interrupt handling. Page permissions restrict which memory is accessible in each domain. Running a process as root changes its OS credentials; it does not make every instruction in that user process execute in kernel mode. The kernel checks authority when servicing requests.

A **system call** is controlled entry into a kernel service. On x86-64 Linux, a wrapper commonly sets the syscall number and arguments in defined registers and executes `syscall`; AArch64 uses `svc`. The syscall ABI differs from the ordinary function-call ABI. Entry code establishes trusted kernel state, validates the request, checks user-provided addresses and permissions, performs work, then returns a result or error. A pointer is not trusted merely because the caller supplied it.

## Walkthrough: write versus timer

For a small write to standard output:

1. A library wrapper prepares the descriptor, user buffer pointer and length.
2. The syscall instruction transfers control to a configured kernel entry point. It is not a jump to an arbitrary privileged address.
3. The kernel checks the descriptor and safely accesses the buffer. Output may complete, fail, or block waiting for capacity.
4. A completed request can return directly to the same thread. A blocked request gives the scheduler a reason to run other work.

A **hardware interrupt** is asynchronous relative to the current instruction stream: a device completion or timer event, for example. Interrupt controllers route events to CPUs and manage delivery/priority. A timer lets the kernel regain control even if an application loops forever.

1. A timer event reaches a CPU; architecture-specific entry code preserves enough interrupted state and enters a handler.
2. The kernel accounts for time and may mark scheduling as needed. Not every timer event means a time slice expired; tickless configurations need not interrupt at a fixed rate.
3. At a safe scheduling point, the scheduler may retain the current runnable thread or choose another. Interrupt handling and scheduling are separate decisions.
4. If another thread is chosen, the kernel preserves the outgoing context and restores the incoming one before execution resumes.

**Synchronous exceptions** arise from the current instruction, such as invalid instructions, division faults or page faults. A deliberately software-generated trap, such as a breakpoint, is also synchronous. A syscall is deliberate entry, not an external device interrupt. Terminology differs among ISAs; timing and cause are useful distinctions. A Linux signal is an OS notification to a process/thread, not a synonym for a CPU interrupt.

## What changes during a context switch

A thread has an instruction position, stack pointer, registers and other architectural state, including floating-point/vector state as required. The OS preserves/restores that context. Switching processes may also select a different address space; tagged translations can avoid flushing every TLB entry. Switching threads within one process normally retains the same mappings.

A **process** owns an address space and resources; **threads** are execution streams within it, each with its own register state and stack. **Preemptive multitasking** lets the OS take a CPU away from runnable work. Concurrent tasks overlap in lifetime; parallel tasks execute at the same instant on different execution resources. One core can exhibit races through preemption alone.

A syscall changes privilege; a process switch changes which task runs. Either can occur without the other. Frequent switching can cost scheduler work and disturb caches, but avoiding all switches is not a useful general objective.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-context-switch-caption">
<strong class="diagram-title">Switching execution streams preserves state</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-context-switch-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 505" width="760" height="505" role="img" aria-labelledby="arch-context-switch-title arch-context-switch-desc">
<title id="arch-context-switch-title">Switching execution streams preserves state</title><desc id="arch-context-switch-desc">At a scheduling point the kernel saves A’s architectural state and restores B’s, including instruction position, stack pointer and registers. B resumes its own execution stream.</desc>
<defs><marker id="arch-context-switch-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<text x="20" y="30" class="v-tag" text-anchor="start">TIME FLOWS DOWN · ILLUSTRATIVE, NOT A TIMING MEASUREMENT</text><rect x="20" y="60" width="190" height="68" rx="8" class="v-panel"/><text x="34" y="89" class="v-label" text-anchor="start">Thread A</text><text x="34" y="113" class="v-small" text-anchor="start">Running</text><rect x="285" y="60" width="190" height="68" rx="8" class="v-panel"/><text x="299" y="89" class="v-label" text-anchor="start">Kernel</text><text x="299" y="113" class="v-small" text-anchor="start">Scheduling point</text><rect x="550" y="60" width="190" height="68" rx="8" class="v-panel"/><text x="564" y="89" class="v-label" text-anchor="start">Thread B</text><text x="564" y="113" class="v-small" text-anchor="start">Saved / runnable</text><path d="M115 130V180H378V208" class="v-wire" marker-end="url(#arch-context-switch-arrow)"/><rect x="265" y="210" width="230" height="68" rx="8" class="v-core"/><text x="279" y="239" class="v-label" text-anchor="start">Save A’s context</text><text x="279" y="263" class="v-small" text-anchor="start">PC · stack · registers</text><path d="M380 280V318" class="v-wire" marker-end="url(#arch-context-switch-arrow)"/><rect x="265" y="320" width="230" height="68" rx="8" class="v-core"/><text x="279" y="349" class="v-label" text-anchor="start">Restore B’s context</text><text x="279" y="373" class="v-small" text-anchor="start">PC · stack · registers</text><path d="M497 355H645V408" class="v-wire" marker-end="url(#arch-context-switch-arrow)"/><rect x="550" y="410" width="190" height="68" rx="8" class="v-panel"/><text x="564" y="439" class="v-label" text-anchor="start">Thread B</text><text x="564" y="463" class="v-small" text-anchor="start">Running</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">Threads in one process normally share mappings. Switching processes may also select a different address space; required vector state must be preserved too.</p>
<figcaption id="arch-context-switch-caption">A context switch restores a thread, not merely its instruction pointer.</figcaption></figure>

## Shared state needs a protocol

`counter = counter + 1` is conceptually load, add, store. Two workers can both read 10 and both store 11, losing one update. A native C **data race**—unsynchronized conflicting accesses, at least one a write—is undefined behavior, not just permission to lose an occasional increment. `volatile` does not repair it.

An **atomic read-modify-write** makes a single update indivisible to participating threads. `fetch-add` increments and returns the old value. **Compare-and-swap (CAS)** changes a value only if it still matches an expected value; retry loops must handle contention and repeated failures. An atomic counter fixes that counter, not all relationships with other data.

**Coherence** coordinates a location’s cached copies. **Memory consistency** governs allowed ordering/visibility across operations and locations. Publishing a payload then a ready flag needs synchronization: a release store observed by an acquire load can make preceding payload writes visible to the consumer. ARM64 generally permits more hardware reordering than x86-64, but both require correct language-level synchronization. A barrier is an ordering constraint, not a command to flush data to disk. Prefer language atomics and locks to hand-written CPU fences; the kernel’s [memory-barrier guide](https://www.kernel.org/doc/html/v6.2/core-api/wrappers/memory-barriers.html) explains why ordering differs from cache coherence.

A **mutex** protects a critical section and can put contending waiters to sleep. A **spinlock** waits by repeatedly checking in CPU time; it wastes work if the owner cannot run. Keep shared critical sections small without removing necessary synchronization. For parallel data aggregation, private counters plus reduction often scale better than a hot shared atomic: even correct atomic writes can bounce a cache line between cores.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-lost-update-caption">
<strong class="diagram-title">Two increments can lose one update</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-lost-update-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 490" width="760" height="490" role="img" aria-labelledby="arch-lost-update-title arch-lost-update-desc">
<title id="arch-lost-update-title">Two increments can lose one update</title><desc id="arch-lost-update-desc">Both workers can load ten, compute eleven and separately store eleven. Two indivisible fetch-add operations instead move the counter from ten to eleven to twelve.</desc>
<defs><marker id="arch-lost-update-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<text x="20" y="28" class="v-tag" text-anchor="start">SEPARATE ATOMIC LOADS / STORES · COMPOSITION IS NOT ATOMIC</text><text x="110" y="70" class="v-label" text-anchor="middle">Worker A</text><text x="380" y="70" class="v-label" text-anchor="middle">Shared counter</text><text x="650" y="70" class="v-label" text-anchor="middle">Worker B</text><rect x="275" y="90" width="210" height="46" rx="8" class="v-core"/><text x="289" y="119" class="v-label" text-anchor="start">10</text><path d="M273 113H110V157" class="v-wire" marker-end="url(#arch-lost-update-arrow)"/><path d="M487 113H650V157" class="v-wire" marker-end="url(#arch-lost-update-arrow)"/><text x="110" y="185" class="v-small" text-anchor="middle">load 10 → add 1</text><text x="650" y="185" class="v-small" text-anchor="middle">load 10 → add 1</text><path d="M110 198V235H273" class="v-wire" marker-end="url(#arch-lost-update-arrow)"/><rect x="275" y="212" width="210" height="46" rx="8" class="v-panel"/><text x="289" y="241" class="v-label" text-anchor="start">store 11</text><path d="M650 198V310H487" class="v-wire" marker-end="url(#arch-lost-update-arrow)"/><rect x="275" y="285" width="210" height="46" rx="8" class="v-panel"/><text x="289" y="314" class="v-label" text-anchor="start">store 11</text><rect x="100" y="395" width="560" height="68" rx="8" class="v-core"/><text x="114" y="424" class="v-label" text-anchor="start">Indivisible fetch-add updates</text><text x="114" y="448" class="v-small" text-anchor="start">10 → 11 → 12; the two workers serialize here</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">This illustrates separately atomic loads/stores. Unsynchronized conflicting non-atomic C accesses are undefined behavior, not just a lost update.</p>
<figcaption id="arch-lost-update-caption">Protect the whole update with read-modify-write or a lock; coherence alone is not enough.</figcaption></figure>

## Experiment 1 — A defined lost update, then a repair

**Setup:** C11 compiler and POSIX threads. Use `work=$(mktemp -d); cd "$work"`. The broken algorithm uses atomic loads/stores, so its lost update is defined behavior rather than a C data race. A reusable mutex/condition-variable barrier forces both reads before either write.

```bash
cat > counter.c <<'C'
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
static atomic_int count;
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int arrivals;
static int generation;
static void barrier(void) {
    assert(pthread_mutex_lock(&mu) == 0);
    int g = generation;
    if (++arrivals == 2) {
        arrivals = 0; ++generation;
        assert(pthread_cond_broadcast(&cv) == 0);
    } else {
        while (g == generation) assert(pthread_cond_wait(&cv, &mu) == 0);
    }
    assert(pthread_mutex_unlock(&mu) == 0);
}
static void *worker(void *unused) {
    (void)unused;
    int old = atomic_load(&count);
    barrier();
    atomic_store(&count, old + 1);
    barrier();
    atomic_fetch_add(&count, 1);
    return NULL;
}
int main(void) {
    pthread_t a, b;
    assert(pthread_create(&a, NULL, worker, NULL) == 0);
    assert(pthread_create(&b, NULL, worker, NULL) == 0);
    assert(pthread_join(a, NULL) == 0);
    assert(pthread_join(b, NULL) == 0);
    printf("count=%d (one lost update, then two indivisible increments)\n",
           atomic_load(&count));
    assert(atomic_load(&count) == 3);
    assert(pthread_cond_destroy(&cv) == 0);
    assert(pthread_mutex_destroy(&mu) == 0);
}
C
cc -std=c11 -Wall -Wextra -pthread counter.c -o counter && ./counter
```

**Observe and interpret:** The load/store phase deterministically ends at 1, not 2; then two fetch-add operations produce 3. Atomic individual operations did not make their composition atomic. Replace the first load/store sequence with fetch-add to preserve both updates and yield 4 overall. A mutex around a complete increment is another repair. Do not compile this assert-based teaching self-check with `-DNDEBUG`, which removes assertions containing thread calls. Cleanup: remove `counter counter.c`, leave and remove the temporary directory.

## Experiment 2 — Available CPUs and syscall entry

**Setup:** Python 3, Linux/macOS; read-only. Optional Linux tracing requires an already installed `strace` and policy allowing it; skip if unavailable.

```bash
python3 - <<'PYTHON'
import os
print("reported logical CPUs:", os.cpu_count())
if hasattr(os, "sched_getaffinity"):
    allowed = sorted(os.sched_getaffinity(0))
    assert allowed
    print("allowed CPUs:", allowed)
else:
    print("this Python/platform does not expose sched_getaffinity")
print("PID:", os.getpid())
PYTHON
# Optional, Linux only:
strace -e trace=write python3 -c 'import os; os.write(1, b"hello\n")'
```

**Observe and interpret:** Affinity can restrict where a thread runs without changing the host’s reported logical CPU count. CPU quotas can further limit total runtime. Pinning does not reserve a physical core or prevent an SMT sibling from running. The optional trace shows a kernel `write` request and returned byte count, not proof of a process switch. Tracing perturbs timing; it is not a benchmark. Cleanup: none; no affinity is changed.

## Linux connection and self-check

[Processes](04-linux-processes.md) explains scheduling, signals and thread lifecycles; [Permissions](05-users-groups-permissions.md) explains credentials checked by kernel services. Parallel data operators need synchronization if they share metadata even when each worker processes a different partition.

1. **Does every syscall run another process?** No. A completed operation can return to the same thread without scheduling another.
2. **Does a timer interrupt guarantee a switch?** No. The kernel can resume the interrupted task.
3. **Is atomic load followed by atomic store an atomic increment?** No. Another worker can act between them; use read-modify-write or a lock.
4. **Why not spin for a disk operation?** Spinning consumes CPU during a lengthy wait while other work could run.

## Recap and transition

Privilege protects machine state, interrupts enable asynchronous entry, and synchronization coordinates shared execution. [I/O and boot](00-06-io-storage-and-boot.md) uses all three to connect software with devices and startup.

---

[← Previous: 00.4](00-04-memory-addressing-and-virtual-memory.md) · [Next: 00.6 →](00-06-io-storage-and-boot.md)
