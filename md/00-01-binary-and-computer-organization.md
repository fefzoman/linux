# 00.1 — Binary Data & Computer Organization

A schema says that a field is an integer. A file contains only bytes. The agreement between producer and consumer—width, sign, byte order and layout—is what turns those bytes back into a value. Hardware has the same problem: it moves bit patterns; instructions determine their meaning.

## Objectives and prerequisites

Bring Python experience and comfort running commands. After this lesson, you should be able to encode a typed value, decode it under a different interpretation, calculate a small address offset, and explain the path between storage, RAM and a CPU. No electronics background is needed.

## The machine that holds the bytes

![CPU registers exchange instructions and data with RAM; controllers connect persistent storage and peripherals through interconnects.](images/0001-computer-organization.png)

The **central processing unit (CPU)** executes instructions. **Random-access memory (RAM)** holds instructions and active data while power is present. Persistent storage keeps data across restarts. A storage controller accepts requests and transfers blocks; a network controller exchanges packets. Interconnects—often called buses even when they are point-to-point links—carry addresses, data and control messages. A peripheral does not normally become part of the CPU just because it shares the motherboard.

In the **stored-program**, or Von Neumann, model, instructions are data stored in memory too. Loading an executable makes its instruction bytes available to the CPU. This is a programming model, not a literal diagram of every modern processor: separate instruction/data caches, multiple cores and device transfers create several paths. Executable permissions also prevent arbitrary data pages from automatically becoming executable.

A memory address identifies a location, usually a byte in the address space visible to the current program. Consecutive addresses select consecutive bytes, not consecutive Python objects. Four bytes beginning at address `0x1000` occupy `0x1000` through `0x1003`. A pointer is a value used to identify such a location; it is not the contents stored there. Later we will distinguish program-visible addresses from physical RAM locations.

## From a value to bits

A **bit** has two possible values. Eight bits form a byte on the platforms in this course. Binary place values are powers of two: `00001101` means 8 + 4 + 1 = 13. Hexadecimal groups four bits into a digit, so the same byte is `0x0d`. Adding binary `0111 + 0001` gives `1000`: carries work just as in decimal, but at base two.

An unsigned eight-bit integer ranges from 0 to 255. In **two’s complement**, the highest bit has negative weight: `11111111` means −128 + 64 + 32 + 16 + 8 + 4 + 2 + 1 = −1. The same bits read as unsigned mean 255. There is no sign label attached to the byte.

With a fixed width, values may not fit. Keeping only the low eight bits of 256 produces zero. C unsigned arithmetic wraps modulo 2 raised to the width; signed overflow in C is undefined behavior, not a portable wraparound technique. Python integers instead grow until resource limits intervene; `int.to_bytes` rejects values that do not fit the requested representation. A file reader must validate lengths before arithmetic or allocation rather than rely on truncation.

Capacity units also require an agreement: 1 KiB is 1,024 bytes, 1 MiB is 1,048,576 bytes, while 1 KB is 1,000 bytes and 1 MB is 1,000,000 bytes. A 4 KiB block is 4,096 bytes. A block number is not itself a byte address; multiplying it by a block size converts units.

**Word size** describes a machine’s natural register/arithmetic width, but is not a promise that all types have that width. x86-64 has 64-bit general-purpose registers and normally 64-bit user pointers; a C `int` commonly remains 32 bits. A flat 32-bit byte address can name at most 4 GiB of distinct bytes. A 64-bit pointer format has a much larger theoretical range, but CPUs and operating systems commonly implement fewer usable address bits. ARM64 has similar distinctions; neither architecture name specifies installed RAM capacity.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-byte-contract-caption">
<strong class="diagram-title">The bits do not carry a type</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-byte-contract-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 325" width="760" height="325" role="img" aria-labelledby="arch-byte-contract-title arch-byte-contract-desc">
<title id="arch-byte-contract-title">The bits do not carry a type</title><desc id="arch-byte-contract-desc">Eight one bits represent 255 when unsigned and minus one with signed two’s-complement weights. Only the highest bit changes weight.</desc>
<defs><marker id="arch-byte-contract-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<text x="20" y="26" class="v-tag" text-anchor="start">ONE BYTE · TWO INTERPRETATIONS</text><rect x="20" y="47" width="82" height="60" rx="8" class="v-core"/><text x="61" y="86" class="v-label" text-anchor="middle">1</text><text x="61" y="135" class="v-mono" text-anchor="middle">-128</text><rect x="110" y="47" width="82" height="60" rx="8" class="v-core"/><text x="151" y="86" class="v-label" text-anchor="middle">1</text><text x="151" y="135" class="v-mono" text-anchor="middle">64</text><rect x="200" y="47" width="82" height="60" rx="8" class="v-core"/><text x="241" y="86" class="v-label" text-anchor="middle">1</text><text x="241" y="135" class="v-mono" text-anchor="middle">32</text><rect x="290" y="47" width="82" height="60" rx="8" class="v-core"/><text x="331" y="86" class="v-label" text-anchor="middle">1</text><text x="331" y="135" class="v-mono" text-anchor="middle">16</text><rect x="380" y="47" width="82" height="60" rx="8" class="v-core"/><text x="421" y="86" class="v-label" text-anchor="middle">1</text><text x="421" y="135" class="v-mono" text-anchor="middle">8</text><rect x="470" y="47" width="82" height="60" rx="8" class="v-core"/><text x="511" y="86" class="v-label" text-anchor="middle">1</text><text x="511" y="135" class="v-mono" text-anchor="middle">4</text><rect x="560" y="47" width="82" height="60" rx="8" class="v-core"/><text x="601" y="86" class="v-label" text-anchor="middle">1</text><text x="601" y="135" class="v-mono" text-anchor="middle">2</text><rect x="650" y="47" width="82" height="60" rx="8" class="v-core"/><text x="691" y="86" class="v-label" text-anchor="middle">1</text><text x="691" y="135" class="v-mono" text-anchor="middle">1</text><text x="20" y="167" class="v-small" text-anchor="start">Two’s-complement weights</text><path d="M380 179V215" class="v-wire" marker-end="url(#arch-byte-contract-arrow)"/><rect x="20" y="232" width="340" height="68" rx="8" class="v-panel"/><text x="34" y="261" class="v-label" text-anchor="start">Unsigned: 255</text><text x="34" y="285" class="v-small" text-anchor="start">128 + 64 + 32 + 16 + 8 + 4 + 2 + 1</text><rect x="400" y="232" width="340" height="68" rx="8" class="v-core"/><text x="414" y="261" class="v-label" text-anchor="start">Signed: −1</text><text x="414" y="285" class="v-small" text-anchor="start">−128 + 64 + 32 + 16 + 8 + 4 + 2 + 1</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">The width and signedness belong to the representation contract, not to the stored byte.</p>
<figcaption id="arch-byte-contract-caption">One bit pattern, two integer values.</figcaption></figure>

## Walkthrough: one record in memory

Suppose an on-disk record contains a one-byte tag followed by a four-byte count equal to `0x01020304`.

1. Choose a format, not just a type name: unsigned tag, unsigned 32-bit count, little-endian, no padding.
2. Encode the tag 7 as `07`; encode the count as `04 03 02 01`. Little-endian puts the least significant byte at the lowest address. Big-endian would put `01` first.
3. Store the resulting five bytes. Incrementing the record address by one reaches the first count byte.
4. Decode the four count bytes using the same width and byte order. Reading them as big-endian gives `0x04030201`, a different integer without any change to the file.

A native C struct may instead put three padding bytes after the tag so that the count starts at an address divisible by four. **Alignment** is this address requirement/preference; **padding** is unused layout space inserted to satisfy it, including at the end so arrays remain aligned. Packed layouts remove padding but may cause slower or unsupported unaligned accesses. Never serialize a native struct blindly: padding, byte order and type sizes are not a portable wire format, and padding can expose uninitialized memory. Decode fields explicitly.

<figure class="lesson-diagram vector-figure" aria-labelledby="arch-record-layout-caption">
<strong class="diagram-title">Same fields, different byte layout</strong>
<div class="vector-scroll" role="region" aria-labelledby="arch-record-layout-caption" tabindex="0">
<svg class="vector-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 325" width="760" height="325" role="img" aria-labelledby="arch-record-layout-title arch-record-layout-desc">
<title id="arch-record-layout-title">Same fields, different byte layout</title><desc id="arch-record-layout-desc">The packed record has tag 07 at offset zero and little-endian count 04 03 02 01 at offsets one through four. A common native layout inserts three padding bytes so the count starts at offset four.</desc>
<defs><marker id="arch-record-layout-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="var(--muted)"/></marker></defs>
<text x="20" y="28" class="v-tag" text-anchor="start">PACKED FILE · 5 BYTES</text><text x="20" y="175" class="v-tag" text-anchor="start">COMMON NATIVE C LAYOUT · 8 BYTES</text><rect x="20" y="48" width="82" height="56" rx="8" class="v-core"/><text x="61" y="83" class="v-mono" text-anchor="middle">07</text><text x="61" y="126" class="v-mono" text-anchor="middle">+0</text><rect x="110" y="48" width="82" height="56" rx="8" class="v-core"/><text x="151" y="83" class="v-mono" text-anchor="middle">04</text><text x="151" y="126" class="v-mono" text-anchor="middle">+1</text><rect x="200" y="48" width="82" height="56" rx="8" class="v-core"/><text x="241" y="83" class="v-mono" text-anchor="middle">03</text><text x="241" y="126" class="v-mono" text-anchor="middle">+2</text><rect x="290" y="48" width="82" height="56" rx="8" class="v-core"/><text x="331" y="83" class="v-mono" text-anchor="middle">02</text><text x="331" y="126" class="v-mono" text-anchor="middle">+3</text><rect x="380" y="48" width="82" height="56" rx="8" class="v-core"/><text x="421" y="83" class="v-mono" text-anchor="middle">01</text><text x="421" y="126" class="v-mono" text-anchor="middle">+4</text><rect x="20" y="195" width="82" height="56" rx="8" class="v-core"/><text x="61" y="230" class="v-mono" text-anchor="middle">07</text><text x="61" y="273" class="v-mono" text-anchor="middle">+0</text><rect x="110" y="195" width="82" height="56" rx="8" class="v-soft"/><text x="151" y="230" class="v-mono" text-anchor="middle">pad</text><text x="151" y="273" class="v-mono" text-anchor="middle">+1</text><rect x="200" y="195" width="82" height="56" rx="8" class="v-soft"/><text x="241" y="230" class="v-mono" text-anchor="middle">pad</text><text x="241" y="273" class="v-mono" text-anchor="middle">+2</text><rect x="290" y="195" width="82" height="56" rx="8" class="v-soft"/><text x="331" y="230" class="v-mono" text-anchor="middle">pad</text><text x="331" y="273" class="v-mono" text-anchor="middle">+3</text><rect x="380" y="195" width="82" height="56" rx="8" class="v-core"/><text x="421" y="230" class="v-mono" text-anchor="middle">04</text><text x="421" y="273" class="v-mono" text-anchor="middle">+4</text><rect x="470" y="195" width="82" height="56" rx="8" class="v-core"/><text x="511" y="230" class="v-mono" text-anchor="middle">03</text><text x="511" y="273" class="v-mono" text-anchor="middle">+5</text><rect x="560" y="195" width="82" height="56" rx="8" class="v-core"/><text x="601" y="230" class="v-mono" text-anchor="middle">02</text><text x="601" y="273" class="v-mono" text-anchor="middle">+6</text><rect x="650" y="195" width="82" height="56" rx="8" class="v-core"/><text x="691" y="230" class="v-mono" text-anchor="middle">01</text><text x="691" y="273" class="v-mono" text-anchor="middle">+7</text><text x="110" y="151" class="v-small" text-anchor="start">count starts at +1</text><text x="380" y="298" class="v-small" text-anchor="start">count starts at +4</text>
</svg></div>
<p class="vector-hint">Scroll horizontally to read the full diagram.</p>
<p class="diagram-note">Illustrative native layout, not a C guarantee. Padding is not a portable file format; decode each field explicitly.</p>
<figcaption id="arch-record-layout-caption">Little-endian count 0x01020304 with tag 7; offsets are byte offsets.</figcaption></figure>

## Floating point is a different interpretation

IEEE 754 binary64, commonly used for Python floats, divides 64 bits into a sign, an 11-bit exponent and a 52-bit fraction. Normal finite values have an implicit leading binary 1, yielding 53 significant bits. The exponent scales that significand by a power of two. Subnormal values near zero use a different leading-bit rule; special exponent patterns represent infinity and **NaN** (not a number).

A finite binary fraction cannot represent one tenth exactly, just as a finite decimal cannot represent one third exactly. Each operation rounds to a representable result; therefore `0.1 + 0.2` need not equal the representable value selected for `0.3`. Large magnitudes have larger gaps between representable values. NaN is not equal to itself, and infinity is not a large finite integer. Python raises exceptions for some operations, such as ordinary division by zero, instead of always producing an IEEE infinity.

For money or exact identifiers, choose scaled integers or decimal arithmetic with explicit rounding rules. For measured quantities, compare with a domain-appropriate tolerance. Changing display precision does not make the stored value exact.

## Experiment 1 — Interpret the same bytes

**Setup:** Python 3 on Linux or macOS, x86-64 or ARM64. This uses only the standard library and writes no files.

```bash
python3 - <<PY
import math
import struct
from decimal import Decimal
n = 0x01020304
raw = n.to_bytes(4, "little")
print(raw.hex(), int.from_bytes(raw, "big"))
assert int.from_bytes(raw, "little") == n
assert int.from_bytes(b"\xff", "big", signed=True) == -1
print(struct.pack("<BI", 7, n).hex())
print(struct.unpack("<f", struct.pack("<I", 0x3f800000))[0])
print(0.1 + 0.2, (0.1).as_integer_ratio())
assert 0.1 + 0.2 != 0.3
assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
assert float(2**53) == float(2**53 + 1)
assert math.isnan(float("nan"))
print("representation checks passed")
PY
```

**Observe and interpret:** `04030201` reverses significance under big-endian decoding. Integer bits `0x3f800000` become float 1.0 when reinterpreted. The lost increment at 2 raised to 53 demonstrates spacing, not an arithmetic unit failure. Cleanup: none. See Python’s [format byte-order and alignment rules](https://docs.python.org/3/library/struct.html) when defining interchange formats.

## Experiment 2 — Measure native layout

**Setup:** Linux/macOS with a C compiler (`cc`), either architecture. Work in a fresh temporary directory; remove only the listed files afterward.

```bash
work=$(mktemp -d)
cd "$work"
cat > layout.c <<C
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
struct Record { uint8_t tag; uint32_t count; };
int main(void) {
    printf("pointer=%zu int=%zu record=%zu count-offset=%zu\n",
           sizeof(void *), sizeof(int), sizeof(struct Record),
           offsetof(struct Record, count));
    assert(offsetof(struct Record, count) >= sizeof(uint8_t));
    assert(sizeof(struct Record) >= 5);
}
C
cc -std=c11 -Wall -Wextra layout.c -o layout && ./layout
```

**Observe and interpret:** Common 64-bit platforms print pointer size 8, int size 4, record size 8 and count offset 4. Those are observations about this application binary interface, not universal C requirements. Compare the five-byte Python packed record with this native struct; the difference is padding, not missing data. Cleanup: `rm layout layout.c`, then `cd /` and `rmdir "$work"`.

## Linux connection and self-check

File formats and executable headers specify binary layouts; system calls take arguments with defined widths and pointers. Filesystem blocks group bytes into allocation and transfer units. [Linux fundamentals](01-linux-overview.md) and [Filesystems](02-filesystems.md) build on these distinctions.

1. **Does `ff` mean −1?** Only under an eight-bit signed two’s-complement interpretation; unsigned decoding gives 255.
2. **Can a 64-bit process assume every integer occupies eight bytes?** No. Register width, pointer width and language type widths differ.
3. **A five-byte record becomes eight bytes in C. Is the file corrupt?** Not necessarily: native alignment can insert padding. Use the specified serialized layout.
4. **Will rounding floats to two displayed decimals fix an exact aggregation?** No. Display formatting does not change previous rounding; choose appropriate numeric semantics before aggregation.

## Recap and transition

Bytes acquire meaning from a representation contract; addresses identify locations, and layout governs how values occupy them. Next, [CPU execution](00-02-cpu-and-instruction-execution.md) follows instruction bytes through registers and function calls.

---

[Next: 00.2 →](00-02-cpu-and-instruction-execution.md)
