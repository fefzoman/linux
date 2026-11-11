# 00.3 — Memory Hierarchy & CPU Caches

A scan can process millions of adjacent values quickly while a much smaller linked structure crawls. Both may perform simple arithmetic. The difference is often how soon the next address becomes available and how much useful data each transfer brings.

## Objectives and prerequisites

After [00.2](00-02-cpu-and-instruction-execution.md), you can distinguish instruction latency from throughput. Here you will classify locality, explain cache hits and evictions, distinguish bandwidth from latency, and recognize contention and non-uniform memory access. Experiments require Python 3; the native benchmark additionally needs `cc` on Linux/macOS, x86-64 or ARM64.

## A hierarchy, not one memory speed

![Registers, private caches, a possibly shared last-level cache, DRAM and storage form progressively larger and generally slower tiers; another core participates in coherence.](images/0003-memory-hierarchy.png)

Registers are small and directly used by instructions. Level-one (**L1**) caches are tiny and close to execution, often split into instruction and data caches. **L2** is larger; **L3**, where present, often acts as a shared **last-level cache (LLC)**. Actual sharing differs: not every cache is private, not every last-level cache is shared across every core, and some CPUs have no L3.

An L1 hit can take a few cycles; lower-cache hits take more, DRAM often takes tens to hundreds of nanoseconds, and an actual SSD request is commonly on a microsecond scale or longer. These are orders of magnitude, not timing guarantees. Frequency, topology, queueing and access patterns matter. A cache miss means “not here,” not “go straight to RAM”: another cache level or another core may supply the line. Storage is not automatically consulted on a CPU cache miss; the operating system must arrange I/O when memory contents are not resident.

A **cache line** is the transfer/coherence unit, commonly 64 bytes on x86-64, but platform-dependent. A load of one eight-byte value may bring neighboring values too. **Spatial locality** uses those neighbors; **temporal locality** reuses data before eviction. The **working set** is the data actively needed in a phase, not necessarily the entire process allocation.

## Walkthrough: a column scan

Imagine summing a million contiguous 64-bit integers.

1. The CPU issues a load for the first value. Its line is looked up in the cache hierarchy; a miss eventually obtains it from a lower level or memory.
2. With a 64-byte line, eight adjacent values occupy that transfer. Later loads can reuse it instead of requesting eight separate lines.
3. Hardware prefetchers may recognize the stream and request later lines before the CPU needs them. Independent misses can overlap, approaching a bandwidth limit.
4. A second pass may hit caches if the working set fits. If it exceeds effective capacity, earlier lines may already have been evicted.
5. A pointer chain instead reveals the next address only after loading the current pointer. Even if it transfers few bytes, it may expose one long-latency dependency after another.

This explains why columnar execution can be efficient: reading one numeric column avoids transferring unrelated row fields and makes vector loads possible. Arrow-style contiguous buffers support this directly; Parquet storage must first be decoded into usable in-memory representations. Compression, filtering and conversion costs remain. A format name does not guarantee cache residency.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-line-locality-caption">
<strong class="diagram-title">Same bytes, different dependencies</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-line-locality-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 350" width="760" height="350" role="img" aria-labelledby="arch-line-locality-title arch-line-locality-desc">
<title id="arch-line-locality-title">Same bytes, different dependencies</title><desc id="arch-line-locality-desc">A 64-byte cache line contains eight adjacent eight-byte values. A scan reuses neighbors. In a pointer chain, each completed load reveals the next address, limiting overlap.</desc>
<defs><marker id="arch-line-locality-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<text x="20" y="28" class="v-tag" text-anchor="start">CONTIGUOUS SCAN · ONE ILLUSTRATIVE 64-BYTE LINE</text><rect x="20" y="50" width="82" height="58" rx="8" class="v-core"/><text x="61" y="86" class="v-mono" text-anchor="middle">v0</text><text x="61" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="110" y="50" width="82" height="58" rx="8" class="v-core"/><text x="151" y="86" class="v-mono" text-anchor="middle">v1</text><text x="151" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="200" y="50" width="82" height="58" rx="8" class="v-core"/><text x="241" y="86" class="v-mono" text-anchor="middle">v2</text><text x="241" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="290" y="50" width="82" height="58" rx="8" class="v-core"/><text x="331" y="86" class="v-mono" text-anchor="middle">v3</text><text x="331" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="380" y="50" width="82" height="58" rx="8" class="v-core"/><text x="421" y="86" class="v-mono" text-anchor="middle">v4</text><text x="421" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="470" y="50" width="82" height="58" rx="8" class="v-core"/><text x="511" y="86" class="v-mono" text-anchor="middle">v5</text><text x="511" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="560" y="50" width="82" height="58" rx="8" class="v-core"/><text x="601" y="86" class="v-mono" text-anchor="middle">v6</text><text x="601" y="132" class="v-small" text-anchor="middle">8 bytes</text><rect x="650" y="50" width="82" height="58" rx="8" class="v-core"/><text x="691" y="86" class="v-mono" text-anchor="middle">v7</text><text x="691" y="132" class="v-small" text-anchor="middle">8 bytes</text><path d="M25 160H735" class="v-wire" marker-end="url(#arch-line-locality-arrow)"/><text x="380" y="187" class="v-small" text-anchor="middle">Adjacent values reuse the fetched line</text><text x="20" y="235" class="v-tag" text-anchor="start">POINTER CHASE · NEXT ADDRESS DEPENDS ON THIS LOAD</text><rect x="20" y="260" width="180" height="68" rx="8" class="v-panel"/><text x="34" y="289" class="v-label" text-anchor="start">load A</text><text x="34" y="313" class="v-small" text-anchor="start">next pointer</text><path d="M202 294H288" class="v-wire" marker-end="url(#arch-line-locality-arrow)"/><rect x="290" y="260" width="180" height="68" rx="8" class="v-panel"/><text x="304" y="289" class="v-label" text-anchor="start">load B</text><text x="304" y="313" class="v-small" text-anchor="start">next pointer</text><path d="M472 294H558" class="v-wire" marker-end="url(#arch-line-locality-arrow)"/><rect x="560" y="260" width="180" height="68" rx="8" class="v-panel"/><text x="574" y="289" class="v-label" text-anchor="start">load C</text><text x="574" y="313" class="v-small" text-anchor="start">next pointer</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">64-byte lines are a common example, not universal. Prefetching and overlap can help scans; a pointer chain exposes dependent-load latency.</p>
<figcaption id="arch-line-locality-caption">Spatial locality is about useful neighbors; serial dependency is about when the next address is known.</figcaption></figure>

## Capacity, conflicts and writes

A cache is commonly divided into **sets**, each with a limited number of **ways**. An address maps to a set and a tag identifies which line occupies a way. An eight-way set holds eight competing lines, not eight arbitrary parts of all memory. Too many active lines mapping to the same set cause conflict evictions even if total working-set size is below the advertised capacity. Replacement policies choose a victim; real hardware need not implement exact least-recently-used ordering.

With **write-through**, writes propagate to a lower level as well as updating the cache. With **write-back**, a dirty line can remain in cache until writeback is needed. Neither means “durable on disk.” CPU caches, the OS page cache and device write caches are distinct layers.

**Cache coherence** coordinates cached copies of the same memory location. MESI is one conceptual protocol, with Modified, Exclusive, Shared and Invalid states: a writer obtains ownership and other copies may be invalidated. This is coordination among caches, not a mutex around a multi-instruction update.

**False sharing** occurs when two cores write different variables on the same cache line. There is no logical data dependency, but ownership can bounce between cores. Padding can help when measurement confirms this cause; indiscriminately padding every value wastes capacity and bandwidth. True sharing—two workers updating the same counter—requires a different design, such as per-worker aggregation with a final reduction.

Coherence does not itself specify ordering among different addresses; the concurrency lesson separates it from memory consistency.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-false-sharing-caption">
<strong class="diagram-title">Different counters can still contend</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-false-sharing-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 375" width="760" height="375" role="img" aria-labelledby="arch-false-sharing-title arch-false-sharing-desc">
<title id="arch-false-sharing-title">Different counters can still contend</title><desc id="arch-false-sharing-desc">Core A writes one variable and core B writes another in the same coherence line. Ownership of that line moves between cores despite no logical dependency between the variables.</desc>
<defs><marker id="arch-false-sharing-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<rect x="20" y="20" width="240" height="68" rx="8" class="v-panel"/><text x="34" y="49" class="v-label" text-anchor="start">Core A</text><text x="34" y="73" class="v-small" text-anchor="start">Writes counter A</text><rect x="500" y="20" width="240" height="68" rx="8" class="v-panel"/><text x="514" y="49" class="v-label" text-anchor="start">Core B</text><text x="514" y="73" class="v-small" text-anchor="start">Writes counter B</text><path d="M140 90V140H250V183" class="v-wire" marker-end="url(#arch-false-sharing-arrow)"/><path d="M620 90V140H510V183" class="v-wire" marker-end="url(#arch-false-sharing-arrow)"/><rect x="120" y="185" width="520" height="100" rx="8" class="v-core"/><text x="380" y="213" class="v-tag" text-anchor="middle">ONE SHARED COHERENCE LINE</text><rect x="145" y="229" width="220" height="40" rx="8" class="v-panel"/><text x="255" y="255" class="v-mono" text-anchor="middle">counter A</text><rect x="395" y="229" width="220" height="40" rx="8" class="v-panel"/><text x="505" y="255" class="v-mono" text-anchor="middle">counter B</text><path d="M150 320H610" class="v-wire" marker-end="url(#arch-false-sharing-arrow)" marker-start="url(#arch-false-sharing-arrow)"/><text x="380" y="349" class="v-small" text-anchor="middle">Write ownership moves between cores</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">Coherence is not a lock. Padding can help measured false sharing, but wastes capacity when applied indiscriminately.</p>
<figcaption id="arch-false-sharing-caption">False sharing: independent variables, shared transfer and ownership unit.</figcaption></figure>

## Bottlenecks and topology

**Latency** is time to obtain a result; **bandwidth** is bytes transferred per second. A single dependent load stream may be latency-bound while barely using the available bandwidth. Many independent streams can saturate DRAM channels and become bandwidth-bound. Arithmetic-heavy work with cache-resident inputs may instead be compute-bound. Larger cache capacity helps only if it changes reuse or miss behavior.

Memory channels provide parallel paths to DRAM, but adding cores does not multiply channel bandwidth indefinitely. On **non-uniform memory access (NUMA)** systems, CPUs and memory form nodes. Remote-node memory travels through another interconnect, usually adding latency and consuming shared bandwidth. Linux placement often follows the thread that first faults in writable pages, subject to policy; allocating a buffer from one thread and touching it from another can matter. Containers may hide topology and virtual machines may present a simplified one.

For Spark executors, DuckDB operators or ClickHouse scans, more threads can stop helping when bandwidth saturates or cross-node accesses grow. Disk spilling introduces another hierarchy boundary altogether. Identify the limiting resource before treating “high CPU usage” as proof of compute saturation.

## Experiment 1 — Working set and dependent traversal

**Setup:** `cc`, fresh temporary directory (`work=$(mktemp -d); cd "$work"`). The largest buffer is 8 MiB; work is bounded. The shuffled cycle uses every index once.

```bash
cat > locality.c <<C
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static uint32_t state = 42;
static uint32_t next_random(void) {
    state = state * 1664525u + 1013904223u;
    return state;
}
int main(void) {
    volatile uint64_t sink = 0;
    for (size_t n = 1024; n <= 1048576; n *= 32) {
        uint32_t *order = malloc(n * sizeof(*order));
        uint32_t *link = malloc(n * sizeof(*link));
        if (!order || !link) { free(order); free(link); return 1; }
        for (size_t i = 0; i < n; ++i) order[i] = (uint32_t)i;
        for (size_t i = n - 1; i > 0; --i) {
            size_t j = next_random() % (i + 1);
            uint32_t t = order[i]; order[i] = order[j]; order[j] = t;
        }
        for (size_t i = 0; i < n; ++i) link[order[i]] = order[(i + 1) % n];
        clock_t start = clock();
        uint64_t sum = 0;
        for (int r = 0; r < 16; ++r)
            for (size_t i = 0; i < n; ++i) sum += link[i];
        sink = sum;
        double scan = (double)(clock() - start) / CLOCKS_PER_SEC;
        uint32_t p = order[0];
        start = clock();
        for (int r = 0; r < 16; ++r)
            for (size_t i = 0; i < n; ++i) p = link[p];
        double chase = (double)(clock() - start) / CLOCKS_PER_SEC;
        assert(p == order[0]); sink += p;
        printf("%zu entries: scan %.6f s chase %.6f s check %llu\n",
               n, scan, chase, (unsigned long long)sink);
        free(order); free(link);
    }
}
C
cc -O2 -std=c11 -Wall -Wextra locality.c -o locality && ./locality
```

**Observe and interpret:** Larger pointer chains commonly cost more per access than scans because their loads depend on prior results. Small timings can be below timer resolution. Both loops traverse the same link array, but the scan can vectorize and overlap work; this is deliberately a workload comparison, not a measurement of one isolated cache level. Repeat and normalize by entries × 16; do not compare raw total seconds across sizes. Cleanup: remove `locality locality.c`, leave and remove the temporary directory.

## Experiment 2 — Row-major versus column-wise traversal

**Setup:** Python 3 standard library. The flat array has 262,144 eight-byte values, about 2 MiB; Python loop overhead remains significant.

```bash
python3 - <<PY
from array import array
from statistics import median
from time import perf_counter
n = 512
a = array("d", [1.0]) * (n * n)
def row():
    total = 0.0
    for r in range(n):
        for c in range(n): total += a[r*n+c]
    return total
def column():
    total = 0.0
    for c in range(n):
        for r in range(n): total += a[r*n+c]
    return total
for fn in (row, column):
    times = []
    for _ in range(3):
        start = perf_counter()
        assert fn() == n*n
        times.append(perf_counter() - start)
    print(fn.__name__, median(times))
PY
```

**Observe and interpret:** Row traversal uses adjacent addresses; column traversal strides by 4,096 bytes. It may also stress address-translation caches, covered next. A small or inconsistent difference does not refute locality: interpreter costs and cache capacity can mask it. This is row-major storage; a column-major representation would reverse the preferred traversal. Cleanup: none.

## Linux connection and self-check

[Processes](04-linux-processes.md) distinguishes process memory from CPU state. Optional Linux tools such as `lscpu` describe topology; `perf stat` can expose hardware counters where host policy permits it. Counter availability differs across CPUs and VMs; do not bypass host restrictions to collect them.

1. **A 16 MiB working set fits a 32 MiB LLC. Are misses impossible?** No; sharing, conflicts and replacement reduce effective capacity, and first accesses still miss.
2. **A pointer chase uses little bandwidth but runs slowly. What helps explain it?** Serial dependency exposes latency rather than saturating bandwidth.
3. **Why can separate per-thread counters still contend?** If they share a coherence line, writes transfer ownership: false sharing.
4. **Will a CPU cache miss read an SSD?** No. Cache hardware searches lower levels; missing resident virtual pages involve the OS, not a direct cache-to-SSD fallback.

## Recap and transition

Reuse, adjacency and independent requests determine how well a workload uses the hierarchy. [Virtual memory](00-04-memory-addressing-and-virtual-memory.md) adds another lookup before a byte can be accessed: translating its address.

---

[← Previous: 00.2](00-02-cpu-and-instruction-execution.md) · [Next: 00.4 →](00-04-memory-addressing-and-virtual-memory.md)
