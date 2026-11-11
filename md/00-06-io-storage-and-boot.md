# 00.6 — I/O Architecture, Storage & Boot Process

Reading a file does not always touch its device. When it does, the CPU usually does not copy every byte out of a disk register itself. Understanding both facts makes storage benchmarks—and the first moments of Linux startup—easier to explain.

## Objectives and prerequisites

Complete [00.5](00-05-privileges-interrupts-and-concurrency.md). You will trace a cached and uncached read, separate DMA from CPU copying, relate queue depth to latency/throughput, and describe firmware’s handoff to Linux. Labs use a bounded Python workload and read-only Linux device inspection. No root, cache dropping or raw-device writes are needed.

## Devices are participants, not passive files

![A process enters the kernel; a page-cache hit returns RAM data while a miss reaches the driver and controller, which DMA-transfers data into RAM and reports completion.](images/0006-io-and-boot.png)

Motherboard interconnects connect CPUs, memory and controllers. **Peripheral Component Interconnect Express (PCIe)** connects devices through links and switches; bandwidth depends on link generation, lane count and sharing. A controller exposes command/status registers and queues. A **driver** is kernel software that understands the device interface and integrates it with OS abstractions.

With **memory-mapped I/O (MMIO)**, some physical address ranges refer to device registers rather than ordinary DRAM. Access has device-specific effects, so drivers use appropriate accessors and ordering rules. An MMIO store is not an ordinary buffer write. User programs normally ask drivers through kernel interfaces instead of mapping arbitrary device registers.

In **programmed I/O**, the CPU transfers data through device accesses. **Polling** checks status repeatedly; an **interrupt-driven** design lets completion notify the CPU. These choices concern progress detection and data movement; they are not mutually exclusive with **direct memory access (DMA)**. With DMA, a controller transfers data between device and memory without a CPU instruction for every byte. The CPU still sets up requests, handles completion and often copies between kernel and user buffers.

DMA addresses need not be user virtual addresses or CPU physical addresses. An **I/O memory management unit (IOMMU)** can translate device-visible addresses and restrict memory access. Drivers arrange valid mappings, buffer lifetimes and ordering; see the kernel’s [DMA mapping guide](https://kernel.org/doc/html/v6.14/core-api/dma-api-howto.html) for the address distinction. DMA does not authorize arbitrary hardware to write any process memory.

## Walkthrough: a buffered file read

Assume an ordinary local buffered read, not direct I/O or a remote filesystem.

1. A process requests a file range. The kernel resolves the descriptor and checks the request.
2. The kernel looks in the **page cache**, RAM holding file contents. On a hit, it can copy cached bytes into the user buffer and return without a device request.
3. On a miss, filesystem/block-layer code determines storage blocks and submits requests through a driver. Read-ahead may fetch nearby data too.
4. The driver prepares buffers and descriptors, places commands on controller queues and notifies the controller, often via MMIO.
5. The controller obtains data from media or its device cache and DMA-transfers it into the prepared RAM buffers. The process may sleep meanwhile.
6. Completion is reported through a queue and commonly an interrupt, or collected by polling. The kernel checks status, marks data available and makes waiters runnable.
7. The scheduler eventually runs the waiting thread; the read copies bytes to its buffer and returns a byte count, possibly short or with an error.

DMA completion is not necessarily an immediate return to the waiting process: other work may run first. Memory-mapped file access changes the user-copy path but still needs residency and I/O mechanisms. A failed device read cannot be treated as valid zero-filled data.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-io-roles-caption">
<strong class="diagram-title">DMA moves data, not responsibility</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-io-roles-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 340" width="760" height="340" role="img" aria-labelledby="arch-io-roles-title arch-io-roles-desc">
<title id="arch-io-roles-title">DMA moves data, not responsibility</title><desc id="arch-io-roles-desc">The CPU and driver prepare buffers and submit commands. The controller DMA-transfers bytes into mapped RAM and reports completion. Kernel work still checks results, wakes waiters and often copies data to userspace.</desc>
<defs><marker id="arch-io-roles-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<rect x="20" y="30" width="300" height="90" rx="8" class="v-panel"/><text x="34" y="59" class="v-label" text-anchor="start">CPU / driver</text><text x="34" y="83" class="v-small" text-anchor="start">Prepare buffers and descriptors</text><text x="34" y="105" class="v-small" text-anchor="start">Submit commands via queues / MMIO</text><rect x="440" y="30" width="300" height="90" rx="8" class="v-core"/><text x="454" y="59" class="v-label" text-anchor="start">Device controller</text><text x="454" y="83" class="v-small" text-anchor="start">Read media / device cache</text><text x="454" y="105" class="v-small" text-anchor="start">Transfer bytes with DMA</text><path d="M322 65H438" class="v-wire" marker-end="url(#arch-io-roles-arrow)"/><text x="380" y="48" class="v-small" text-anchor="middle">submit</text><path d="M438 108H322" class="v-wire" marker-end="url(#arch-io-roles-arrow)"/><text x="380" y="136" class="v-small" text-anchor="middle">complete</text><rect x="20" y="230" width="300" height="90" rx="8" class="v-panel"/><text x="34" y="259" class="v-label" text-anchor="start">Kernel completion work</text><text x="34" y="283" class="v-small" text-anchor="start">Check status · wake waiters</text><text x="34" y="305" class="v-small" text-anchor="start">Copy to user buffer when required</text><path d="M170 122V228" class="v-wire" marker-end="url(#arch-io-roles-arrow)"/><rect x="440" y="230" width="300" height="90" rx="8" class="v-core"/><text x="454" y="259" class="v-label" text-anchor="start">Prepared RAM buffers</text><text x="454" y="283" class="v-small" text-anchor="start">DMA mappings + buffer lifetimes</text><text x="454" y="305" class="v-small" text-anchor="start">IOMMU may translate / restrict</text><path d="M590 122V228" class="v-wire" marker-end="url(#arch-io-roles-arrow)"/><text x="608" y="186" class="v-small" text-anchor="start">DMA</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">Polling and interrupts detect progress; DMA describes data movement. Device-visible addresses need not equal CPU physical or user virtual addresses.</p>
<figcaption id="arch-io-roles-caption">DMA still needs validated mappings, correct ordering and live buffers.</figcaption></figure>

## Storage and performance

A **hard disk drive (HDD)** has moving heads and rotating platters, making random seeks expensive relative to sequential transfer. A **solid-state drive (SSD)** uses flash and an internal controller with translation, garbage collection and erase-block constraints. **Non-Volatile Memory Express (NVMe)** is a storage protocol commonly used over PCIe, with parallel submission/completion queues; it is not a filesystem. A SATA SSD is still an SSD but uses a different interface/protocol. Actual performance depends on the whole path.

Linux **block devices** expose addressable blocks used by filesystems and other consumers. **Character devices** expose driver-defined stream/control behavior rather than a general random-access block interface. These are OS abstractions, not a literal split between characters and binary bytes. Both transfer bytes, and neither should be written blindly.

**Throughput** is bytes per second; **I/O operations per second (IOPS)** counts operations of a specified size; **latency** is elapsed time per operation. **Queue depth** counts outstanding operations. With a stable workload, average outstanding operations are approximately arrival rate × average latency. At depth one, independent device work may be underutilized; increasing depth can improve throughput but increase queueing and tail latency. IOPS for 4 KiB reads cannot be compared directly with throughput for 1 MiB reads.

Sequential access can benefit from read-ahead and larger merged transfers. Random access exposes media latency and increases per-request overhead. A column scan and random join probe can stress different resources on the same SSD. More data-processing workers may saturate queues rather than speed up each request.

The OS page cache uses system RAM and knows file contents. A **device cache** belongs to the controller/device and may hold reads or pending writes. CPU caches are another layer. A successful buffered write is not necessarily durable on media; durability requires the correct synchronization protocol and device guarantees. Do not infer power-loss safety from a fast write benchmark.

A **network interface controller (NIC)** uses similar machinery: receive/transmit queues, descriptors, DMA buffers and completion notifications. Receive processing can combine interrupts with polling under load to reduce overhead. A received packet still needs protocol processing and delivery to the right socket; DMA alone does not turn it into an application message.

## How does the first kernel instruction run?

At reset the CPU starts at an architecture-defined entry state/location, not at a shell. Firmware initializes enough hardware and memory to find/load the next stage. Legacy **Basic Input/Output System (BIOS)** boot commonly starts disk boot-sector code. **Unified Extensible Firmware Interface (UEFI)** firmware can load an EFI executable from an EFI System Partition using firmware services.

A bootloader selects a kernel, places its image and often an initial RAM filesystem (**initramfs**) in memory, supplies boot parameters and transfers control according to a boot protocol. Some UEFI paths launch a kernel EFI stub directly rather than a separate bootloader. Trust verification such as Secure Boot is additional policy, not identical to choosing UEFI.

The kernel initializes its own memory management, interrupt handling, scheduling and drivers. It starts initial user space; an initramfs can supply tools/drivers needed to find, assemble or unlock the real root filesystem. Init continues startup from that root, commonly as PID 1 under systemd. Firmware no longer schedules Linux processes. Containers normally start user space under an already running kernel without rebooting firmware.

This ordering is a dependency chain: the kernel cannot load a root-filesystem driver from an inaccessible root filesystem. Early built-in drivers or initramfs solve that bootstrap problem. Service administration belongs in the later boot lesson, not in firmware experiments here.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-boot-chain-caption">
<strong class="diagram-title">Who loads the first Linux instruction?</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-boot-chain-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 445" width="760" height="445" role="img" aria-labelledby="arch-boot-chain-title arch-boot-chain-desc">
<title id="arch-boot-chain-title">Who loads the first Linux instruction?</title><desc id="arch-boot-chain-desc">At reset firmware begins execution. BIOS boot-sector code or a UEFI executable starts the next stage. A bootloader or kernel EFI stub transfers control to the kernel, which initializes the system and starts early userspace, real-root init and services.</desc>
<defs><marker id="arch-boot-chain-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<rect x="60" y="20" width="640" height="68" rx="8" class="v-panel"/><text x="74" y="49" class="v-label" text-anchor="start">Reset → firmware</text><text x="74" y="73" class="v-small" text-anchor="start">Initialize enough hardware and memory to load the next stage</text><path d="M380 90V128" class="v-wire" marker-end="url(#arch-boot-chain-arrow)"/><rect x="60" y="130" width="640" height="68" rx="8" class="v-panel"/><text x="74" y="159" class="v-label" text-anchor="start">Bootloader / kernel EFI stub</text><text x="74" y="183" class="v-small" text-anchor="start">Load kernel, often initramfs; pass boot parameters</text><path d="M380 200V238" class="v-wire" marker-end="url(#arch-boot-chain-arrow)"/><rect x="60" y="240" width="640" height="68" rx="8" class="v-core"/><text x="74" y="269" class="v-label" text-anchor="start">Kernel initialization</text><text x="74" y="293" class="v-small" text-anchor="start">Set up memory, interrupts, scheduling and drivers</text><path d="M380 310V348" class="v-wire" marker-end="url(#arch-boot-chain-arrow)"/><rect x="60" y="350" width="640" height="68" rx="8" class="v-panel"/><text x="74" y="379" class="v-label" text-anchor="start">Early user space → real root → init</text><text x="74" y="403" class="v-small" text-anchor="start">Initramfs can find / unlock root; PID 1 continues startup</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">BIOS and UEFI have different entry paths; Secure Boot is additional policy. Containers normally start user space under an already running kernel.</p>
<figcaption id="arch-boot-chain-caption">Firmware → bootloader / EFI stub → kernel → early user space → init / services.</figcaption></figure>

## Experiment 1 — Inspect devices and firmware evidence

**Setup:** Linux only, read-only commands. `lsblk` is usually supplied by util-linux; `lspci` by optional pciutils. Sysfs provides a kernel alternative. Do not install tooling merely to complete the exercise.

```bash
lsblk -o NAME,TYPE,SIZE,ROTA,MOUNTPOINTS
# Optional if installed:
lspci
python3 - <<'PYTHON'
from pathlib import Path
print("UEFI interface exposed:", Path("/sys/firmware/efi").exists())
for p in sorted(Path("/sys/class/block").glob("*/queue/rotational"))[:16]:
    print(p.parent.parent.name, "rotational flag:", p.read_text().strip())
for p in sorted(Path("/sys/bus/pci/devices").glob("*/class"))[:8]:
    print(p.parent.name, "PCI class:", p.read_text().strip())
PYTHON
```

**Observe and interpret:** Block devices may be virtual disks or loop devices rather than physical drives. `ROTA=0` is a reported property, not proof of NVMe or a speed guarantee. Containers may expose host devices while hiding firmware; absence of `/sys/firmware/efi` is not conclusive evidence of legacy BIOS outside a full host view. On older `lsblk`, use `MOUNTPOINT` instead of `MOUNTPOINTS`. Do not change partitions, mounts or firmware settings. Cleanup: none.

## Experiment 2 — Warm reads without claiming cold-media measurements

**Setup:** Linux/macOS Python 3. Creates/deletes one private 8 MiB temporary file, possibly on a RAM-backed filesystem. No system cache changes.

```bash
python3 - <<'PYTHON'
import hashlib
import os
import tempfile
import time
block = bytes(range(256)) * 4096
expected = hashlib.sha256(block * 8).hexdigest()
with tempfile.TemporaryFile() as f:
    for _ in range(8):
        f.write(block)
    f.flush()
    os.fsync(f.fileno())
    for run in range(3):
        f.seek(0)
        digest = hashlib.sha256()
        start = time.perf_counter()
        count = 0
        while True:
            data = f.read(1024 * 1024)
            if not data: break
            count += len(data)
            digest.update(data)
        elapsed = time.perf_counter() - start
        assert count == 8 * len(block)
        assert digest.hexdigest() == expected
        print(run, count, "bytes", elapsed, "seconds")
PYTHON
```

**Observe and interpret:** All passes read identical bytes. Even the first is likely warm because this process just wrote the data; `fsync` requests persistence but does not evict the page cache. Hashing/copying contribute to elapsed time. Neither equal nor faster later timings establish device throughput. A credible cold-device experiment needs an isolated environment and suitable tools; do not drop global caches, read raw devices or fill RAM on a shared host to manufacture one. Closing removes the temporary file, including on normal exceptions.

## Linux connection and self-check

[Filesystems](02-filesystems.md) adds names and inode mappings above blocks. [Root directory tree](03-root-directory-tree.md) explains `/dev`, `/proc` and `/sys`. [Boot, services and logs](09-boot-services-and-logs.md) continues from kernel/init to services; [Networking](10-networking.md) follows packets beyond the NIC.

1. **A read returns quickly. Did the SSD respond quickly?** Not necessarily: it may be a page-cache hit with no device request.
2. **Does DMA eliminate CPU work?** No. Setup, synchronization, completion and often user copies still require CPU work.
3. **Why can increasing queue depth worsen latency while improving throughput?** It exposes parallelism but creates queueing and contention.
4. **Is firmware the first Linux process?** No. It executes before the kernel; processes start after the kernel establishes their environment.

## Recap and transition

Devices communicate through controlled interfaces, queues and memory transfers. Firmware makes the initial kernel image executable; the kernel then manages protected concurrent programs. Continue to [Lesson 01 — Linux fundamentals](01-linux-overview.md), where these mechanisms become a connected operating-system model.

[← Previous: 00.5](00-05-privileges-interrupts-and-concurrency.md) · [Next: 01 — Linux fundamentals →](01-linux-overview.md)
