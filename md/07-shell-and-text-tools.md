# Lesson 07 — Linux Shell, Text Processing & 50 Essential Commands

> **Goal:** Understand how a shell turns your input into processes and data flows, then use 50 frequently useful Linux commands confidently. This lesson is a practical progression from the two original Lesson 07 documents, now combining theory, examples, exercises, troubleshooting, and answer explanations in **one Markdown file**.
>
> **Environment:** Linux with Bash and common GNU utilities. Commands marked *optional* may be absent on minimalist distributions/containers. Exercises use a temporary workspace, avoid modifying system files, and need no `sudo`.

## Learning objectives

By the end, you should be able to:

1. Explain the difference between a terminal, shell, builtin, executable, argument, and process.
2. Predict shell expansion, quoting, globbing, and environment inheritance.
3. Trace file descriptors (`0`, `1`, `2`) through redirects and pipelines.
4. Build reliable `grep` → `sort` → `uniq` and `awk`/`sed` transformations.
5. Work safely with filenames containing spaces and select files without fragile text parsing.
6. Interpret exit codes, write a small Bash script, and use 50 essential commands.

---

## 1. Terminal, shell, kernel: who does what?

A **terminal emulator** displays text and sends keystrokes to a terminal session. A **shell** such as Bash is a user-space program that parses input, expands variables and filenames, runs builtins, and starts external programs. The **kernel** creates/schedules processes and services system calls such as reading files or writing to a terminal.

<img src="images/0701-terminal_shell_execution.png" alt="Command execution from terminal through shell to kernel" width="675">

Example:

```bash
ls -l /etc
```

- `ls`: command name; Bash searches its `PATH` for an executable unless a builtin/function/alias takes precedence.
- `-l`: option handled by `ls`, not by Linux itself.
- `/etc`: an **absolute** path argument.
- An external executable receives an argument vector (`argv`), **not** the original string with its quotation marks. Quotes are interpreted by the shell before execution.

A shell **builtin** executes inside the shell itself (e.g., `cd`, `read`, `export`, `type`); an external command normally runs as a separate process. `cd` must affect the calling shell's working directory, which explains why changing directories inside a child shell does not change the parent shell.

```bash
command -v ls             # how the shell resolves the name
type -a ls                # aliases/functions/builtins/PATH candidates
printf '%s\n' "$PATH"    # colon-separated executable-search directories
```

`PATH` determines lookup for a command typed without `/`; it is **not** where files in general are searched. If a command includes `/` (for example `./script.sh`), the shell uses that specific path.

> **Important:** `sudo` is not part of the normal command-execution mechanism. It is a program used for authorized privilege escalation. None of the practice tasks below requires it.

## 2. Parsing, quoting, expansions, and patterns

The shell does work **before** starting a program. In simplified terms it parses syntax and performs expansions (including variable/command substitution, word splitting, and pathname expansion), then applies redirections and runs the command. The exact order and exceptions depend on syntactic context.

<img src="images/0702-quoting_expansion.png" alt="Quoting and expansion examples" width="675">

### 2.1 Quoting rules

| Syntax | Meaning | Example |
|---|---|---|
| `'literal $HOME'` | Literal text; no parameter expansion | Prints `$HOME` |
| `"value: $HOME"` | Expands variables; preserves a single argument | Useful for paths with spaces |
| `\$HOME` | Escapes `$` outside quotes | Literal `$HOME` |
| `"$filename"` | Preserves variable content as one argument | Recommended default |
| `$(command)` | Captures stdout, dropping trailing newlines | `count=$(wc -l < file)` |
| `*.txt` | Filename glob, not a regex | Expands to matching entries |

Compare:

```bash
label='Linux shell'
printf '<%s>\n' '$label'        # <$label>
printf '<%s>\n' "$label"        # <Linux shell>
printf '<%s>\n' $label          # two arguments: <Linux> and <shell>
```

**Practical rule:** Quote expansions: `"$file"`, `"$dir"`, `"$@"`. Unquoted expansions can be split into words and interpreted as glob patterns. `"$@"` is special: it preserves *each* positional argument separately.

### 2.2 Glob patterns are not regular expressions

| Shell filename glob | Meaning | Regex used by `grep` | Meaning |
|---|---|---|---|
| `*.log` | Filenames ending `.log` | `\.log$` | Text ending `.log` |
| `file?.txt` | Exactly one-character slot | `file.\.txt` | Dot matches any character |
| `[ab]*` | Starts with `a` or `b` | `^[ab]` | Lines starting with `a` or `b` |

<img src="images/0703-globs_vs_regex.png" alt="Globs compared with regular expressions" width="675">

In Bash, default unmatched globs usually remain unchanged, and filenames beginning with `.` are normally not matched by `*`. Quote a pattern when the **target command** should interpret it: `find . -name '*.log'`, `grep '^ERROR' app.log`.

### 2.3 Variables, environment, and subshells

```bash
course='Linux'
printf '%s\n' "$course"      # variable in current shell
sh -c 'printf "<%s>\n" "$course"'  # empty (not exported)
export course
sh -c 'printf "<%s>\n" "$course"'  # <Linux>
```

A **shell variable** lives in that shell. An **environment variable** is passed as part of a new process's environment. Child processes inherit environment entries, but cannot directly rewrite the parent shell's variables. `HOME`, `PATH`, `USER` are common examples; shell/environment conventions depend on the login environment.

`$(...)` captures command **stdout**, not stderr. In Bash, the command substitution runs in a subshell context; changes made there do not propagate to your parent shell.

## 3. Files, paths, and safe manipulation

Linux uses one directory tree rooted at `/`. A relative path is interpreted against the process's current working directory. `.` means current directory; `..` means parent; `~` expands to your home directory in suitable shell contexts.

```bash
pwd
ls -lah .
mkdir -p notes/archive
touch notes/todo.txt
cp notes/todo.txt notes/archive/todo-copy.txt
mv notes/todo.txt notes/today.txt
stat notes/today.txt
file notes/today.txt
```

- `rm` usually **does not send files to a desktop Trash**. Verify your target before deletion, especially with recursion and globs.
- `cp -i`, `mv -i`, `rm -i` ask for confirmation in common GNU implementations; never depend on an alias to protect a script.
- `--` conventionally terminates options: `rm -- '-strange-name'`; `./-strange-name` is another safe spelling.
- `ln -s target alias` creates a **symbolic link** containing a target pathname; a hard link (`ln existing newname`) creates another name for the *same inode* on the same filesystem. See your earlier filesystem lesson.
- `find` searches filesystem entries by conditions; `grep` searches *file contents*. Avoid trying to parse `ls` output to select filenames.

## 4. Standard streams, redirects, pipes

Every conventional process starts with these descriptors (a process can change them):

| FD | Name | Default (interactive) | Typical use |
|---|---|---|---|
| `0` | stdin | terminal input | Read input |
| `1` | stdout | terminal display | Write normal output |
| `2` | stderr | terminal display | Write diagnostics |

<img src="images/0704-file_descriptors.png" alt="File descriptors and redirection" width="675">

### 4.1 Redirection is done by the shell

| Form | Result |
|---|---|
| `cmd > out.txt` | Create/truncate output file; stdout only |
| `cmd >> out.txt` | Append stdout |
| `cmd < in.txt` | Redirect stdin from file |
| `cmd 2> err.txt` | Redirect stderr |
| `cmd > all.txt 2>&1` | Redirect stdout and then duplicate it for stderr |
| `cmd 2>&1 > out.txt` | **Not equivalent:** stderr keeps the old stdout destination |
| `cmd > /dev/null 2>&1` | Discard both streams |

**Common trap:** `sort file.txt > file.txt` typically truncates the input before `sort` reads it. Use a different destination, then carefully replace the original if appropriate.

### 4.2 Pipelines are streaming connections

```bash
cat access.log | grep -F 'ERROR' | wc -l
# More direct: grep -Fc 'ERROR' access.log
```

`|` connects stdout of the left process to stdin of the right process; it does **not** mean “run the next command after the first finishes.” Pipeline stages can run simultaneously with bounded buffering. stderr is not automatically piped.

<img src="images/0705-pipeline_processing.png" alt="Data flowing through Linux text tools" width="675">

An effective troubleshooting technique is to run each stage separately and inspect the intermediate output:

```bash
grep -F 'ERROR' access.log
grep -F 'ERROR' access.log | cut -d ' ' -f 2
grep -F 'ERROR' access.log | cut -d ' ' -f 2 | sort | uniq -c
```

### 4.3 Exit statuses and control operators

| Syntax | Behavior |
|---|---|
| `$?` | Exit status of the previous command/pipeline |
| `cmd1 && cmd2` | Run `cmd2` if `cmd1` succeeds (status `0`) |
| `cmd1 || cmd2` | Run `cmd2` if `cmd1` returns nonzero |
| `cmd1 ; cmd2` | Run both, regardless of prior status |
| `cmd1 | cmd2` | Usually returns last stage's status |
| `set -o pipefail` | Bash: report rightmost nonzero pipeline status, if any |

`grep` returns **0** when it finds matches, **1** when it finds none, and **2** on an error (for GNU grep). Thus “nonzero” does not always mean “software malfunction.” Read `$?` immediately, before another command replaces it.

```bash
if grep -Fq 'ERROR' app.log; then
    printf 'Errors were found\n'
else
    printf 'No match, or grep could not read the input\n'
fi
```

For production scripts, distinguish no-match from errors rather than treating both as equivalent.

## 5. Text processing: choose the right operation

<img src="images/0706-text_tool_selection.png" alt="How to choose a text-processing tool" width="675">

| Task | Tool | Example |
|---|---|---|
| Show file contents | `cat`, `less` | `less app.log` |
| First/last records | `head`, `tail` | `tail -n 20 app.log` |
| Filter by pattern | `grep` | `grep -nE 'WARN|ERROR' app.log` |
| Count lines/bytes | `wc` | `wc -l app.log` |
| Sort/group duplicates | `sort`, `uniq` | `sort names.txt \| uniq -c` |
| Extract delimiter-separated columns | `cut` | `cut -d ':' -f 1 /etc/passwd` |
| Replace/transform lines | `sed`, `tr` | `sed 's/old/new/g' file` |
| Calculate grouped values | `awk` | `awk '{s+=$2} END {print s}' file` |
| Both display and save a stream | `tee` | `command \| tee output.txt` |
| Safe batching of file arguments | `find` + `xargs` | `find . -name '*.log' -print0 \| xargs -0 -r grep -l 'ERROR'` |
| Compare two files | `diff` | `diff -u old.txt new.txt` |

**Important distinctions:**

- `sort | uniq -c` counts adjacent equal lines; `uniq` alone does not globally count duplicates.
- `cut -d ','` is **not a CSV parser**: it fails when a quoted CSV field contains commas/newlines. For genuine CSV, use a CSV-aware tool (e.g. Python's `csv` module).
- `grep` is line-oriented. `grep -F` matches literal text; `grep -E` uses extended regular expressions; `grep -n` prints line numbers; `grep -r` traverses directories (not a substitute for `find` when filesystem selection rules matter).
- `sed 's/a/b/g' file` prints modified lines without changing the file. `sed -i` changes files in place and merits a backup or review first.
- GNU `awk` processes input **records** (usually lines), splits on fields (usually runs of whitespace), supports `BEGIN`, `END`, conditions, arrays, sums, and formatted output.
- `xargs` interprets whitespace/quotes by default, so use `-0` with `find -print0` for arbitrary filenames. `xargs -r` is a GNU extension that avoids running on empty input.

## 6. Shell scripts are programs composed of commands

A script combines shell syntax, external commands, arguments, and exit-status checks. For Bash scripts, start with a shebang so the intended interpreter is explicit:

```bash
#!/usr/bin/env bash
set -euo pipefail

input=${1:?Usage: report.sh FILE}
if [[ ! -f "$input" ]]; then
  printf 'Not a regular file: %s\n' "$input" >&2
  exit 1
fi

if count=$(grep -Fc 'ERROR' "$input"); then
  printf 'ERROR lines: %s\n' "$count"
else
  status=$?
  if (( status == 1 )); then
    printf 'ERROR lines: 0\n'
  else
    printf 'grep failed (status %s)\n' "$status" >&2
    exit "$status"
  fi
fi
```

This is illustrative, but **do not adopt `set -e` as a substitute for understanding error control**. It has exceptions in conditionals, pipelines, command substitutions, and other contexts. Prefer explicit checks at important boundaries. The example handles `grep` status `1` (no match) separately from status `2` (error). This is more reliable than assuming every nonzero status means the same thing.

<img src="images/0707-script_control_flow.png" alt="Script inputs, branching, and error handling" width="675">

### 6.1 Common Bash constructs

```bash
name='alice'                       # variable assignment
export name                        # passed to child processes
printf '%s\n' "$name"             # formatted output
read -r answer                     # one line of input, preserve backslashes
for f in ./*.txt; do ...; done     # repeated actions (guard unmatched glob)
if [[ -f "$f" ]]; then ...; fi     # Bash conditional
value=$(some_command)              # stdout capture
bash report.sh input.txt           # explicitly run a Bash script
```

`sh script.sh` invokes `sh` (which might be `dash`, Bash in another mode, etc.); it does **not** promise Bash extensions such as `[[ ... ]]`, arrays, or `pipefail`. `bash script.sh` is correct when you use Bash-specific syntax.

## 7. Top 50 practical Linux commands

The “top” list is a **curated learning priority**, not an objective usage ranking. The first 37 focus on shell/text/file tasks, while the remaining 13 make the list useful for day-to-day Linux work. Some commands are Bash builtins, some are external executables, and some depend on installed packages. Consult `man COMMAND`, `COMMAND --help`, or `help BUILTIN` for system-specific behavior.

### 7.1 Paths and files (commands 1–13)

| # | Command | Common usage | What to remember |
|---:|---|---|---|
| 1 | `pwd` | `pwd -P` | Print current directory; `-P` resolves physical location. |
| 2 | `ls` | `ls -lah /var/log` | List entries; `-l` details, `-a` hidden, `-h` sizes. |
| 3 | `cd` | `cd ~/projects` | Builtin: changes the **current shell** directory. |
| 4 | `mkdir` | `mkdir -p reports/2026` | `-p` creates missing parent directories. |
| 5 | `touch` | `touch report.txt` | Create empty file if absent, otherwise update timestamps. |
| 6 | `cp` | `cp -a src/ backup/` | Copy files; `-a` preserves many attributes and recurses (GNU). |
| 7 | `mv` | `mv old.txt new.txt` | Rename or move; may overwrite a destination. |
| 8 | `rm` | `rm -i note.txt` | Delete entries; `-r` recursively deletes, use extreme care. |
| 9 | `ln` | `ln -s ../data data-link` | Symbolic link vs hard link (different inode behavior). |
| 10 | `file` | `file archive.tar.gz` | Guess file type from content, not extension alone. |
| 11 | `stat` | `stat file.txt` | File metadata, size, inode, timestamps, permissions. |
| 12 | `find` | `find . -type f -name '*.log'` | Walk directory tree using predicates; quote patterns. |
| 13 | `du` | `du -sh ~/Downloads` | Disk *usage* attributable to directory contents. |

`du` vs `df`: `du` sums file/directory usage, whereas `df` reports filesystem capacity and free space. They can differ because of deleted-but-open files, reserved blocks, snapshots, or filesystem metadata.

### 7.2 Read, filter, transform (commands 14–28)

| # | Command | Common usage | What to remember |
|---:|---|---|---|
| 14 | `cat` | `cat notes.txt` | Concatenate/display; avoid huge binary files in terminal. |
| 15 | `less` | `less /var/log/syslog` | Interactive pager; search with `/`, quit with `q`. |
| 16 | `head` | `head -n 5 app.log` | Start of a stream/file. |
| 17 | `tail` | `tail -f app.log` | End of file; `-f` follows appended data. |
| 18 | `wc` | `wc -l file.txt` | Count newlines (`-l`), words (`-w`), bytes (`-c`). |
| 19 | `grep` | `grep -nF 'ERROR' app.log` | Filter lines; `-F` literal, `-E` regex, `-n` line number. |
| 20 | `sort` | `sort -n numbers.txt` | Sort records; `-n` numeric, default lexicographic/locale-aware. |
| 21 | `uniq` | `sort x \| uniq -c` | Only compares **adjacent** lines. |
| 22 | `cut` | `cut -d ':' -f 1 /etc/passwd` | Select delimited fields; not full CSV parser. |
| 23 | `tr` | `tr '[:lower:]' '[:upper:]'` | Translate/delete characters from stdin. |
| 24 | `sed` | `sed 's/old/new/g' file` | Stream-edit text; prints result by default. |
| 25 | `awk` | `awk '{sum+=$2} END {print sum}' x` | Record/field calculations and mini-programs. |
| 26 | `tee` | `cmd \| tee results.txt` | Split stdin to stdout and a file; default overwrites. |
| 27 | `xargs` | `find . -print0 \| xargs -0 -r ...` | Build command arguments from input safely with NUL delimiters. |
| 28 | `diff` | `diff -u old.txt new.txt` | Compare line-oriented files; output is a unified patch. |

### 7.3 Shell interaction and help (commands 29–37)

| # | Command | Common usage | What to remember |
|---:|---|---|---|
| 29 | `printf` | `printf '%s\n' "$value"` | Reliable formatted output; often better than `echo`. |
| 30 | `echo` | `echo 'hello'` | Convenient output; option/escape behavior varies by shell. |
| 31 | `read` | `IFS= read -r line` | Read input into variables without backslash processing. |
| 32 | `export` | `export MODE=dev` | Builtin: add variable to child-process environment. |
| 33 | `command` | `command -v python3` | Builtin: check command lookup without relying on `which`. |
| 34 | `type` | `type -a grep` | Builtin: discover aliases, functions, builtins, executables. |
| 35 | `man` | `man grep` | Browse manual pages; press `q` to exit. |
| 36 | `history` | `history \| tail` | View interactive shell history; contents may be sensitive. |
| 37 | `tar` | `tar -czf backup.tar.gz folder/` | Archive + optional compression; list via `tar -tzf`. |

`printf` is especially important because shell `echo` variants differ in their interpretation of `-n` and backslashes. For scripts, prefer `printf '%s\n' "$value"`.

### 7.4 System and network basics (commands 38–50)

These are included because text tooling is frequently used to diagnose systems. Prior lessons cover processes and permissions in more depth. **Observation commands are safe; administration commands require judgment.**

| # | Command | Common usage | What to remember |
|---:|---|---|---|
| 38 | `df` | `df -hT /` | Capacity and filesystem type at a mount point. |
| 39 | `free` | `free -h` | RAM/swap summary; `available` differs from `free`. |
| 40 | `ps` | `ps aux` | Process snapshot (Linux/procps form). |
| 41 | `top` | `top` | Live process/CPU/memory view; quit `q`. |
| 42 | `kill` | `kill -TERM PID` | Send signal, not necessarily “kill immediately.” |
| 43 | `chmod` | `chmod 640 private.txt` | Change mode bits; think file vs directory semantics. |
| 44 | `id` | `id` | Current UID, GID, supplementary groups. |
| 45 | `sudo` | `sudo some-command` | Run an authorized command with elevated privileges. |
| 46 | `uname` | `uname -a` | Kernel/system identifiers; not distribution release alone. |
| 47 | `ip` | `ip -brief addr` | Inspect/configure network interfaces (iproute2). |
| 48 | `ss` | `ss -tln` | Inspect listening TCP sockets; `-p` for processes when allowed. |
| 49 | `curl` | `curl -I https://example.com` | HTTP response headers; network access required. |
| 50 | `ssh` | `ssh user@host` | Encrypted remote shell; verify server identity/keys. |

**Useful commands beyond this finite list:** `mktemp`, `date`, `test`/`[`, `env`, `gzip`, `systemctl`, `journalctl`, `ping`, `rsync`, `sha256sum`, `git`, and distribution package managers. The list is intentionally not a claim that any 50 commands cover all of Linux.

### 7.5 What combinations matter more than memorization

<img src="images/0708-commands_map.png" alt="Fifty commands grouped by what they help you do" width="675">

Typical real tasks involve a small handful of commands in sequence:

```bash
# Count the most frequent log levels (requires simple, space-delimited logs)
awk '{print $2}' app.log | sort | uniq -c | sort -nr

# Investigate a port conflict (read-only)
ss -tln | grep -F ':8080'

# Identify large files beneath your workspace (GNU find)
find . -type f -printf '%s %p\n' | sort -nr | head -n 10

# Read error output and still preserve it to a file
some_command 2>&1 | tee run.log
```

`some_command` is a placeholder, not a literal command to run. When pipe errors matter, enable `pipefail` in Bash and examine the exit status.

## 8. Safety principles for everyday shell use

1. **Look first:** `pwd`, `ls -la`, `find`, `stat`, `file`, `df` before destructive operations.
2. **Quote paths/variables:** `"$path"`, and use `--` where available when filenames can begin with `-`.
3. **Stage changes in a sandbox:** use `mktemp -d` and a work directory; do not experiment in `/etc`, `/usr`, or important repositories.
4. **Inspect before acting:** print proposed file matches before adding `rm`, `chmod`, or `chown`.
5. **Never run arbitrary downloaded scripts blindly:** `curl URL | sh` executes remote code immediately, often without inspection.
6. **Avoid broad privilege escalation:** `sudo` should be an intentional, reviewed action; it is not required for these labs.
7. **Check return codes and stderr:** a pipeline can show plausible output even if one stage fails.
8. **Expect variations:** GNU vs BusyBox implementations and container environments offer different flags and available tools.

---

# Guided practice — theory and exercises in one file

> **Rules:** Use **Bash on Linux**, run the commands in the same shell unless explicitly told otherwise, and perform all file modifications inside a dedicated temporary workspace. No `sudo`. Expected outputs describe a fresh workspace; a different locale or system may vary.

## Lab 1 — Create an isolated workspace

```bash
work_dir=$(mktemp -d) && cd "$work_dir"
# If either step fails, stop the lab instead of running more commands.
printf 'Workspace: %s\n' "$PWD"
printf 'Shell: %s\n' "$BASH_VERSION"
command -v grep sort awk tar
```

**Questions:** Why quote `"$work_dir"`? What makes the directory name unpredictable? What is `PATH` used for? `mktemp` is an additional useful command beyond the top-50 table.

## Lab 2 — Quoting, expansion, and the environment

```bash
lesson_name='Linux shell'
printf '<%s>\n' '$lesson_name'
printf '<%s>\n' "$lesson_name"
printf '<%s>\n' $lesson_name
sh -c 'printf "child: <%s>\n" "$lesson_name"'
export lesson_name
sh -c 'printf "child: <%s>\n" "$lesson_name"'
```

**Predict:** How many lines come from each `printf`? Why does the child see the variable only after `export`?

## Lab 3 — Files, filenames, and overwrite vs append

```bash
printf '%s\n' alice bob alice carol bob > names.txt
printf '%s\n' dave >> names.txt
printf '%s\n' 'spaces are allowed' > 'lesson notes.txt'
ls -lah
head -n 2 names.txt
tail -n 2 names.txt
wc -l < names.txt
printf '[%s]\n' ./*.txt
```

**Expected:** `names.txt` has **6 lines**. Explain why `>` and `>>` behave differently and why glob results with spaces remain single pathnames when expanded directly by the shell.

## Lab 4 — Standard output, error, and exit codes

```bash
cat missing.txt > output.txt 2> errors.txt
status=$?
printf 'cat exit code: %s\n' "$status"
wc -c output.txt
cat errors.txt
grep -F 'nobody' names.txt
printf 'grep exit code: %s\n' "$?"
```

**Expected:** `output.txt` is empty, `errors.txt` contains the missing-file diagnostic, `cat` status is nonzero, and no-match `grep` normally returns `1`.

Try safely reversing redirect order:

```bash
cat missing.txt 2>&1 > other-output.txt
```

**Observe:** Why is the error shown in the terminal rather than in `other-output.txt`?

## Lab 5 — Build a pipeline step by step

```bash
grep -n '^a' names.txt
grep -F 'bob' names.txt | wc -l
sort names.txt
sort names.txt | uniq -c
sort names.txt | uniq -c | sort -nr
```

**Expected:** `bob` occurs twice; `alice` occurs twice. `uniq` without `sort` may miss duplicates separated by other lines.

## Lab 6 — Transform text without destroying the original

```bash
sed 's/alice/ALICE/g' names.txt > renamed.txt
cat names.txt
cat renamed.txt
printf '%s\n' 'alice 10' 'bob 20' 'carol 15' > scores.txt
awk '{print $1}' scores.txt
awk '{total += $2} END {print total}' scores.txt
cut -d ' ' -f 2 scores.txt
```

**Expected:** the sum is **45**. Explain why `renamed.txt` changes but `names.txt` does not. Why is the `awk` program quoted?

## Lab 7 — Analyze realistic log data

Create reproducible sample input:

```bash
cat > app.log <<'LOG'
2026-10-20 INFO api request-ok
2026-10-20 ERROR db timeout
2026-10-20 WARN api slow
2026-10-20 ERROR db timeout
2026-10-20 INFO worker complete
2026-10-20 ERROR api bad-request
2026-10-20 WARN worker retry
LOG
```

Exercises:

```bash
grep -nE 'WARN|ERROR' app.log
awk '{print $2}' app.log | sort | uniq -c | sort -nr
awk '$2 == "ERROR" {print $3}' app.log | sort | uniq -c
awk '$2 == "ERROR" {n++} END {print n+0}' app.log
```

**Expected:** `ERROR=3`, `WARN=2`, `INFO=2`, and among errors `db=2`, `api=1`. Why is counting `$2` appropriate **only because** the sample format is whitespace-delimited and stable?

## Lab 8 — Regex vs globs

```bash
touch error.log access.log notes.txt
grep -E '^2026-10-20 (WARN|ERROR)' app.log
find . -maxdepth 1 -type f -name '*.log'
printf '%s\n' ./*.log
```

**Explain:** Which expression matches *file paths*, which matches *file lines*, and why are quotation marks used differently?

## Lab 9 — Filenames with spaces: safe selection

```bash
mkdir -p incoming
printf '%s\n' ERROR > 'incoming/one file.log'
printf '%s\n' INFO > 'incoming/second file.log'
find incoming -type f -name '*.log' -print0 |
  xargs -0 -r grep -lF 'ERROR'
```

**Expected:** Only `incoming/one file.log` is printed. `-print0` and `-0` preserve filenames safely; `-r` is a GNU extension. Filenames can even contain newlines, which is why space/newline splitting is not safe here.

## Lab 10 — Inspect local process and network state (read-only)

```bash
ps -p "$$" -o pid,ppid,stat,comm
uname -srm
df -hT .
free -h
```

Optionally, if installed:

```bash
ip -brief addr
ss -tln
```

**Questions:** Which output refers to a **process**, which to **physical/virtual memory**, and which to a **filesystem**? Container environments may have a small process list and missing networking tools.

## Lab 11 — File permissions, archive inspection, extraction

```bash
mkdir -p data restored
cp names.txt scores.txt data/
chmod 600 data/names.txt
stat data/names.txt
tar -czf data.tar.gz data
tar -tzf data.tar.gz
tar -xzf data.tar.gz -C restored
find restored -type f
```

**Expected:** the archive lists `data/`, `data/names.txt`, and `data/scores.txt`. The restored tree contains both files. Inspect archive paths before extracting an unfamiliar archive, and extract it into a dedicated directory.

## Lab 12 — Save pipeline output while viewing it

```bash
awk '{print $2}' app.log | sort | uniq -c | tee level-counts.txt
cat level-counts.txt
```

**Explain:** Which operation writes the terminal? Which writes `level-counts.txt`? Why is `tee` preferable to redirecting the last stage if you want to see and save the output?

## Lab 13 — A small Bash report script

```bash
cat > report.sh <<'BASH'
#!/usr/bin/env bash
set -o pipefail
file=${1:?Usage: bash report.sh FILE}
if [[ ! -r "$file" ]]; then
  printf 'Cannot read %s\n' "$file" >&2
  exit 2
fi
printf 'Levels by frequency:\n'
awk '{print $2}' "$file" | sort | uniq -c | sort -nr
BASH

bash report.sh app.log
bash report.sh missing.log
printf 'Last status: %s\n' "$?"
```

**Expected:** the first run prints frequencies; the second exits **2** and prints an error to stderr. The script uses Bash because `[[ ... ]]` and `pipefail` are Bash features.

## Lab 14 — Explore documentation and refine understanding

```bash
man grep
man bash
help cd
command -v grep
(type -a grep)  # Bash subshell group for display; parentheses are shell syntax
history | tail -n 5
```

`man` may be missing in minimal containers. If so, try the command's `--help` or `help` for shell builtins. **Task:** find the `grep` options for case-insensitive search, count of matching lines, and recursive search; explain which one is appropriate in a given problem.

---

## Self-check: 20 questions

1. What is the difference between a terminal and a shell?
2. Why does `cd` need to run in the current shell?
3. What is the role of `PATH`, and what happens when the command contains `/`?
4. When does `'$HOME'` differ from `"$HOME"`?
5. What happens when `"$@"` is expanded?
6. Is `*.log` a regular expression? How is it different from `\.log$`?
7. Why should you write `find . -name '*.log'` rather than an unquoted pattern?
8. What do file descriptors `0`, `1`, and `2` represent?
9. Why is `cmd > all.txt 2>&1` not equal to `cmd 2>&1 > all.txt`?
10. What is dangerous about `sort file > file`?
11. Does a pipeline send stderr into its next stage?
12. How does `set -o pipefail` change a pipeline's exit status?
13. Why is `grep` exit status `1` not necessarily an application error?
14. Why might `uniq -c` fail to count all duplicates unless you sort first?
15. Why isn't `cut -d ','` a reliable full CSV parser?
16. Why do we combine `find -print0` with `xargs -0`?
17. Does `sed 's/a/b/' file` modify `file` by default?
18. What is the difference between `du` and `df`?
19. What is the difference between running `bash script.sh` and `sh script.sh`?
20. Why should a script not blindly use `sudo` or pipe a remote download into `sh`?

<details>
<summary><strong>Answer key — expand after attempting the questions</strong></summary>

1. Terminal handles an interactive text interface; shell parses/executes command language.
2. It changes the shell process's own current working directory; a child cannot change its parent's directory.
3. Colon-separated command lookup directories; an explicit path bypasses `PATH` lookup for that command.
4. Single quotes preserve `$HOME` literally; double quotes expand it.
5. Each positional parameter stays a separate argument, even if it contains spaces.
6. No: a glob matches filenames; regex `\.log$` matches text ending in `.log`.
7. Quoting postpones pattern interpretation until `find`, allowing it to test each visited filename.
8. stdin, stdout, stderr.
9. Redirects run left-to-right; duplication captures the destination that existed at that point.
10. Output redirection truncates the file before `sort` reads it.
11. No. Pipes connect stdout by default.
12. It returns the rightmost nonzero status in a failed pipeline, rather than simply the last command's status.
13. `grep` uses `1` for no matching lines.
14. `uniq` compares only adjacent equal records.
15. Proper CSV allows quoting, embedded delimiters, and multiline values.
16. NUL separators preserve filenames containing spaces, tabs, or newlines.
17. No; it writes transformed text to stdout unless told to edit in place.
18. `du`: measured usage of reachable files/directories; `df`: filesystem capacity and free space.
19. `bash` selects Bash; `sh` selects the platform's `/bin/sh`, which may reject Bash extensions.
20. Both can execute unreviewed or overprivileged actions; inspect content, limit privileges, and check sources.

</details>

## Compact operator and syntax reference (not additional commands)

| Syntax | Meaning |
|---|---|
| `>` / `>>` / `<` | Redirect stdout overwrite / append / stdin |
| `2>` / `2>&1` | stderr to file / duplicate stdout destination for stderr |
| `\|` | stdout pipeline |
| `&&` / `\|\|` / `;` | conditional success / conditional nonzero / unconditional separator |
| `$(...)` | command substitution, strips trailing newlines |
| `name=value` | shell assignment (no spaces around `=`) |
| `$?` / `$$` / `$!` | previous status / shell PID / recent background job PID |
| `"$@"` | each argument preserved separately |
| `*`, `?`, `[abc]` | shell filename glob patterns |
| `[[ ... ]]` | Bash conditional expression |
| `for ...; do ...; done` | shell loop |
| `# ...` | shell comment (outside quotes) |

### Next suggested lesson

Build on these skills with **Linux storage, filesystems, inodes, symbolic links, and mount points**, or advance to **Bash scripting, functions, traps, process substitution, and robust automation**. The most useful competency is learning to compose and **verify** small commands—not memorizing 50 flags in isolation.
