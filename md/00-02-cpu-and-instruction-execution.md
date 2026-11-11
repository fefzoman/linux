# 00.2 — CPU Architecture & Instruction Execution

A Python expression can look like one operation while executing thousands of machine instructions. To reason about CPU time, separate the program’s meaning from the machinery used to deliver it.

## Objectives and prerequisites

Complete [00.1](00-01-binary-and-computer-organization.md). You should leave able to trace a loop through registers, explain a function call, distinguish an instruction set from a processor implementation, and predict why extra clock speed or logical CPUs might not accelerate a workload.

## A core executes an instruction stream

![Instructions pass through fetch, decode, execution and retirement; registers feed execution units and a mispredicted branch redirects fetching.](images/0002-instruction-execution.png)

A **core** has control logic, architectural registers and execution resources such as an **arithmetic logic unit (ALU)**, load/store units and floating-point/vector units. Its clock coordinates work; one tick does not mean one completed instruction. An **instruction set architecture (ISA)** defines encodings and visible behavior. A **microarchitecture** is a particular implementation: different x86-64 CPUs can run the same instruction bytes with different cache sizes, pipelines and throughput.

x86-64 and ARM64 are different ISAs. Ordinary x86 instructions have variable-length encodings; AArch64 instructions use fixed 32-bit encodings. Assembly names are a readable notation for these encodings, not another language the CPU interprets at runtime. ARM64 is not merely x86 with renamed registers.

**General-purpose registers** hold working values and addresses. The instruction pointer (`RIP` on x86-64; program counter concept on ARM64) identifies instruction flow. The stack pointer (`RSP` on x86-64) locates the current stack; condition flags record comparison/arithmetic outcomes where the ISA uses them. These are architectural state: an operating system must preserve the necessary state when resuming a thread. Internally a core may have many more physical registers and rename architectural registers onto them.

## From source to an executable

A C compiler lowers source into machine-specific operations, optionally displaying them as assembly. The assembler produces object code plus symbols and relocation information. The linker combines objects and libraries, resolves references and writes an executable. An operating-system loader maps its segments and starts execution. Dynamic libraries can require additional runtime linking.

Python usually follows a different first step: the interpreter compiles Python source into Python bytecode, then native interpreter instructions implement that bytecode. A just-in-time (JIT) implementation may compile hot code into native instructions. A vectorized Python library can spend most of its time inside compiled native loops. Thus Python source-line counts do not measure retired machine instructions.

The **application binary interface (ABI)** specifies how separately compiled code cooperates: argument/return registers, stack alignment, preserved registers and object layout. On the common Linux x86-64 System V ABI, initial integer/pointer arguments use `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9`; an integer result commonly uses `RAX`. AArch64 commonly starts arguments in `x0`–`x7`, returning a scalar in `x0`. Other platforms have different ABIs; never copy a register recipe without identifying the target.

## Walkthrough: sum, call, return

Consider `long add(long a, long b) { return a + b; }` called inside a loop accumulating integers 0 through 9.

1. At a non-inlined call, the caller places arguments according to the ABI. Some live values must be saved because argument/temporary registers may be overwritten.
2. On x86-64, `call` records a return address on the stack and redirects the instruction pointer. On AArch64, a branch-with-link records the return address in a link register; a function that makes more calls may save it on its stack.
3. The callee computes a sum and places the result in the designated return register. A leaf function may not allocate a stack frame at all.
4. Return restores control to the instruction after the call. The caller updates the accumulator and loop counter, compares with the bound and branches backward while needed.
5. Optimizations can inline the function, combine iterations or calculate a constant result. Source structure is not a promise of a literal call or loop in the executable.

A stack frame is therefore an ABI-managed region used for things such as saved state, spills and local values, not a mandatory box containing every source variable. Recursion needs multiple live call states and can exhaust the available stack.

## What happens inside the core

**Fetch → decode → execute → retire** is a useful model. Fetch obtains instruction bytes, decode identifies operations (often internal micro-operations), execution produces tentative results, and retirement commits completed instructions in architectural order on typical out-of-order cores. This preserves the ISA-visible result even if independent work runs in another order internally.

**Pipelining** overlaps stages of different instructions. **Superscalar** cores can issue multiple operations per cycle. **Out-of-order execution** chooses ready independent operations while others wait. A dependency chain limits this freedom: the next addition cannot consume a result that has not arrived. A cache miss can stall dependent work even while unrelated instructions proceed.

A branch predictor guesses future control flow so fetching can continue before a condition is resolved. A correct guess keeps resources busy; a misprediction discards wrong-path work and redirects fetching. Wrong-path instructions do not commit ordinary architectural results, although microarchitectural traces such as cache effects can remain. Speculation is not permission to change the program’s answer.

**Latency** measures time from an operation’s inputs to its result. **Throughput** measures completed work per unit time; several pipelined operations can overlap despite nontrivial individual latency. **Cycles per instruction (CPI)** and **instructions per cycle (IPC)** describe aggregate execution for a defined interval. Roughly, time = retired instructions × CPI / clock frequency. Comparing IPC across unrelated instruction streams can mislead: fewer vector instructions may do more useful work than many scalar instructions.

Multiple cores can execute independent streams. **Simultaneous multithreading (SMT)**, branded Hyper-Threading on some Intel processors, exposes multiple logical CPUs sharing one core’s resources. It can fill idle execution slots; it does not double caches, ALUs or memory bandwidth. Parallel work can instead become slower through contention. Cloud vCPU counts alone do not identify physical core capacity.

## Experiment 1 — Inspect a real call

**Setup:** Linux/macOS, `cc`, x86-64 or ARM64. Create a fresh directory with `work=$(mktemp -d); cd "$work"`.

```bash
cat > cpu.c <<C
#include <stdio.h>
long add(long a, long b) { return a + b; }
int main(void) {
    long total = 0;
    for (long i = 0; i < 10; ++i) total = add(total, i);
    printf("%ld\n", total);
    return total != 45;
}
C
cc -O0 -Wall -Wextra -S cpu.c -o cpu-O0.s
cc -O2 -S cpu.c -o cpu-O2.s
cc -O0 -c cpu.c -o cpu.o
cc cpu.o -o cpu && ./cpu
sed -n 1,120p cpu-O0.s
sed -n 1,120p cpu-O2.s
```

**Observe and interpret:** The result must be 45. At `-O0`, find the call, argument moves, stack activity and loop branch; syntax varies by platform. At `-O2`, look for their removal rather than assuming an instruction count. On Linux, optionally run `objdump -d cpu.o`; on platforms with LLVM tools, `llvm-objdump -d cpu.o` is an alternative. On macOS, `otool -tvV cpu.o` can inspect the object. These show encoded instructions rather than source assembly alone. Cleanup: remove `cpu.c cpu-O0.s cpu-O2.s cpu.o cpu`, leave the directory and remove it.

## Experiment 2 — Predictable versus shuffled decisions

**Setup:** Python 3, no dependencies. This bounded benchmark runs the same values through the same decision in two orders.

```bash
python3 - <<PY
import random
import statistics
import time
values = [i & 255 for i in range(200000)]
shuffled = values.copy()
random.Random(42).shuffle(shuffled)
ordered = sorted(values)
def run(xs):
    total = 0
    for x in xs:
        if x >= 128:
            total += x
    return total
assert run(ordered) == run(shuffled)
for name, xs in (("ordered", ordered), ("shuffled", shuffled)):
    run(xs)
    times = []
    for _ in range(5):
        start = time.perf_counter()
        result = run(xs)
        times.append(time.perf_counter() - start)
    print(name, statistics.median(times), result)
PY
```

**Observe and interpret:** Answers agree. Ordered conditions may be easier to predict, but this is an interpreter benchmark, not an isolated branch-misprediction measurement. Python overhead, object locality and runtime implementation can dominate, so equal or reversed timings are legitimate. A native benchmark would also require assembly inspection: a compiler might remove branches using conditional moves or vectorization. Warm caches, CPU frequency changes, virtualization and other processes affect both. Repeat in alternating order before inferring a hardware cause. Cleanup: none.

## Linux connection and self-check

[Processes](04-linux-processes.md) connects saved registers and stacks to scheduling and context switching. A database engine’s vectorized loop can reduce interpreter overhead and expose independent operations, but a dependent hash-table lookup may still wait on memory.

1. **A CPU runs at twice the frequency. Must the query finish twice as fast?** No; memory stalls, I/O and unchanged bandwidth can dominate.
2. **Does executing an operation speculatively mean its result is committed?** No; retirement distinguishes tentative work from architectural progress.
3. **Why can two logical CPUs deliver less than two cores?** SMT siblings compete for shared execution and cache resources.
4. **Why is a function absent from optimized assembly?** Inlining or constant folding can preserve behavior without preserving source-level calls.

For instruction encodings and architectural state, use the [Intel architecture manuals](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html), not timing inferred from source lines.

## Recap and transition

The ISA defines results; the microarchitecture overlaps work while preserving those results. The next lesson, [memory hierarchy](00-03-memory-hierarchy-and-caches.md), explains what execution units wait for.

---

[← Previous: 00.1](00-01-binary-and-computer-organization.md) · [Next: 00.3 →](00-03-memory-hierarchy-and-caches.md)
