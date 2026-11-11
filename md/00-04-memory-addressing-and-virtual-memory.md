# 00.4 — Memory Addressing & Virtual Memory

Two processes can print the same pointer value without sharing the same data. The pointer belongs to an address space, and translation—not the printed number alone—determines which physical memory it reaches.

## Objectives and prerequisites

Complete [00.3](00-03-memory-hierarchy-and-caches.md). You will translate a sample address, distinguish a TLB miss from a page fault, classify faults with and without I/O, and explain why allocating memory does not imply resident RAM. Python 3 suffices for both labs; process maps and fault interpretation are labeled Linux-specific.

## Separate names from locations

![A virtual page number looks up a TLB entry or page tables; a present permitted mapping selects a physical frame while a missing mapping enters the kernel fault handler.](images/0004-address-translation.png)

A process operates in a **virtual address space**. The **memory management unit (MMU)** translates virtual addresses into physical addresses using mappings selected by the operating system. **Physical memory** means machine-addressable memory, commonly backed by DRAM; virtual addresses are names through which software accesses it. In a VM, another translation layer can map guest physical addresses to host memory.

Mappings operate on **pages**, fixed-size aligned virtual regions, associated with physical **frames** of the same size. A 4 KiB base page is a common x86-64 example, not a universal rule; ARM64 systems may use other base page sizes. Each mapping includes permissions such as user access, write access and execute permission. Two processes may map different frames at the same virtual address, or deliberately map the same frame for shared memory.

A **page-table entry (PTE)** contains a frame reference plus control/status information. Multi-level tables split the virtual page number into indexes. Upper levels select lower tables; lower tables identify individual frames or, in some cases, larger mappings. Sparse spaces do not need a flat entry for every possible page. Common x86-64 configurations use four or five levels, depending on hardware and OS configuration.

The **translation lookaside buffer (TLB)** caches recent translations and permissions. A TLB hit can avoid a table walk. A TLB miss need not trap into the kernel: on x86-64 the hardware can walk valid tables and refill it. Page-table accesses themselves use the memory hierarchy. Translation changes require coordination so stale entries are not reused on CPUs running the affected address space.

## Walkthrough: translate `0x12345`

Use a deliberately small address example with 4 KiB pages and ordinary byte addressing.

1. A 4 KiB page is `0x1000` bytes, so the low 12 bits are the offset. `0x12345` splits into virtual page number `0x12` and offset `0x345`.
2. The MMU looks for that page translation in the current address-space context’s TLB entries.
3. On a miss, it follows page-table indexes. Assume a valid user-readable entry maps page `0x12` to physical frame number `0x9a`.
4. The physical byte address is `0x9a000 + 0x345 = 0x9a345`. Translation changes the page base, not the offset.
5. A subsequent access within that virtual page can reuse the cached translation. If the entry is absent or access is forbidden, a synchronous page-fault exception enters the kernel instead.

This arithmetic abstracts away the real multi-level index widths. It does not imply virtual page `0x13` maps next to physical frame `0x9a`: virtual contiguity need not imply physical contiguity.

## What a fault means

A page fault means the current access cannot complete under the current translation/permission state. The kernel examines the address and access type. A valid demand-zero page can receive a physical zeroed frame on first write. A mapped file page may already be in the OS page cache and only need a mapping. These are examples of **minor faults** on Linux: no storage read is required to resolve them. A **major fault** requires I/O, for example reading an unavailable file-backed page. One fault can initiate read-ahead for several pages; counts do not equal individual disk operations.

An invalid pointer or forbidden write may instead produce a signal such as `SIGSEGV`; the kernel cannot fix every fault. A write to a read-only copy-on-write mapping is different: the kernel can legally create a private copy and retry. A fault is therefore neither inherently an error nor inherently disk I/O.

After a typical `fork`, parent and child can share frames under **copy-on-write (COW)** protection. Reads share data; a private write triggers a fault and separates the page. The processes retain independent address spaces even while physical frames are shared. Changing one small item can copy a whole page.

## Allocation, commitment and residency

A process map normally includes executable code, read-only data, writable static data, a **heap** used by allocators, thread **stacks**, shared libraries and file/anonymous memory mappings. Heap allocation is a library operation: it can reuse already-mapped space or ask the OS for more. Not every `malloc` invokes a system call.

**Mapping** reserves a virtual range with specified behavior. **Allocating** obtains an application-owned region, possibly within an existing mapping. **Touching** reads or writes it, potentially causing faults and residency changes. **Commitment** is the OS’s accounting/policy for backing promised writable memory, not a portable synonym for residency. **Resident set size (RSS)** counts resident process pages under OS accounting; virtual size (often VSZ) counts mapped address space, including ranges with no private resident frames.

Linux overcommit policies can allow reservations beyond immediately available backing; successful allocation does not promise every later write will succeed. Under pressure, reclamation, swapping or the out-of-memory (**OOM**) mechanism may intervene. Keep experiments small rather than testing this limit on your workstation.

**Swap** can hold evicted anonymous contents on storage so RAM is available for other uses. Clean file-backed pages can often be discarded and reread from the file instead. Virtual memory exists without swap; swap is only one backing/reclamation mechanism. Fragmentation also has layers: free space in an allocator may not satisfy a particular request, while free physical frames may not form a large contiguous region.

**Huge pages** map larger regions per translation and can reduce TLB pressure and page-table overhead. They may increase allocation/compaction costs or waste space for sparse use. They are not a universal speed switch for data engines; access pattern and policy decide the trade-off.

## Experiment 1 — Inspect the current address space

**Setup:** Linux, Python 3. Read only your own process metadata; container policy may restrict `/proc`. On macOS, the page-size query still works, but `/proc` maps do not exist.

```bash
python3 - <<PY
import os
from pathlib import Path
page = os.sysconf("SC_PAGE_SIZE")
print("page bytes:", page, "PID:", os.getpid())
assert page > 0 and page & (page - 1) == 0
maps = Path("/proc/self/maps")
if maps.exists():
    for line in maps.read_text().splitlines()[:16]:
        print(line)
else:
    print("Linux /proc maps unavailable on this host")
PY
```

**Observe and interpret:** Linux lines show address ranges, permissions, offsets and optional paths. Different permission ranges can belong to the same executable. Anonymous mappings need not have filenames, and a mapping does not show that every page is resident. Address-space layout randomization can change addresses between runs. Cleanup: none.

## Experiment 2 — Reserve, touch, measure

**Setup:** Linux/macOS Python 3. This creates a private 16 MiB anonymous mapping, not a disk file. On Linux, snapshots report current RSS and virtual size; elsewhere only the portable observations and fault counters are available.

```bash
python3 - <<PY
import mmap
import os
import resource
from pathlib import Path
page = os.sysconf("SC_PAGE_SIZE")
size = 16 * 1024 * 1024
def snapshot(label):
    u = resource.getrusage(resource.RUSAGE_SELF)
    print(label, "minor", u.ru_minflt, "major", u.ru_majflt)
    status = Path("/proc/self/status")
    if status.exists():
        print("\n".join(x for x in status.read_text().splitlines()
                        if x.startswith(("VmSize:", "VmRSS:"))))
snapshot("before")
with mmap.mmap(-1, size, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS) as m:
    snapshot("mapped")
    for offset in range(0, size, page):
        m[offset] = 1
    snapshot("written once per page")
    assert m[0] == m[size-page] == 1
snapshot("closed")
PY
```

**Observe and interpret:** Virtual size commonly grows when mapped; RSS and minor faults grow mainly after writes. Major faults should not be needed for demand-zero anonymous pages, but background activity and platform accounting can affect totals. Transparent huge pages may alter fault counts. Do not expect exactly one fault per loop iteration. `ru_maxrss` is a peak, not current RSS, and its units differ across platforms; this lab deliberately avoids using it for current residency. Closing releases the mapping. No other cleanup is needed.

## Linux connection and self-check

[Processes](04-linux-processes.md) develops `mmap`, RSS/VSZ, fork and OOM investigation. Large database reservations can be mostly nonresident, while a small random index can suffer TLB misses. Spilling to disk is an application strategy, distinct from the OS swapping anonymous pages.

1. **A TLB miss occurs. Must Linux read disk?** No: hardware can walk valid resident page tables without a kernel fault.
2. **Two processes use address `0x12345`. Are their bytes equal?** Not necessarily; each address space selects its own mapping.
3. **Allocating 16 GiB succeeds. Is 16 GiB of RAM now private to the process?** No. Reservation, accounting and residency differ.
4. **A child writes one field after fork. Why might RSS grow by more than the field size?** COW operates on pages, and copying/accounting is not field-granular.

## Recap and transition

Virtual memory gives processes isolated names with controlled sharing; translation caches make those names practical. [Privileges and concurrency](00-05-privileges-interrupts-and-concurrency.md) now explains who may change mappings and how execution crosses into the kernel.

---

[← Previous: 00.3](00-03-memory-hierarchy-and-caches.md) · [Next: 00.5 →](00-05-privileges-interrupts-and-concurrency.md)
