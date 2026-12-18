# `-I`, `-L`, `-l`: how a program finds a library

**Goal:** build a tiny shared library, use it from a separate program, and then read this line from [HIP lesson 1](../hip_source_to_gpu/01_first_kernel.md) without guessing:

```
clang++ -x hip --offload-arch=gfx1151 -O2 vector_add.hip -o vector_add -L/scratch/anupsing/migraphx/rocm-10.1.0/lib -lamdhip64
```

## The one idea

A library is searched for at **three separate moments**, by three different programs. Each has its own search list. What you tell one is not passed on to the next.

| Moment | Who searches | For what | You tell it with | Error if not found |
|---|---|---|---|---|
| compile | compiler | the header, `mymath.h` | `-I<dir>` | `fatal error: mymath.h: No such file or directory` |
| link | linker (`ld`) | the library, `libmymath.so` | `-L<dir>` and `-l<name>` | `undefined reference to ...` / `cannot find -lmymath` |
| run | loader (`ld.so`) | `libmymath.so` again | `LD_LIBRARY_PATH`, or an rpath stored in the executable | `error while loading shared libraries: ...` |

- **`-L<dir>`** adds a directory to the linker's search list. It says *where*.
- **`-l<name>`** names the library. The linker puts `lib` in front and `.so` behind, so `-lmymath` means "find `libmymath.so`". If a directory has no `.so`, it accepts `libmymath.a` there.

Without `-L` the linker only looks in system directories such as `/usr/lib`. That is why you never write `-L` for libc.

What the linker and the loader each actually *do*, and why they are two programs, is in [Compiler, linker, loader: follow one call](#compiler-linker-loader-follow-one-call).

## The demo

```
demo/
  mymath/include/mymath.h    the library's header            (plays rocm-10.1.0/include/)
  mymath/src/mymath.cpp      the library's code
  app/main.cpp               a separate program that uses it (plays vector_add.hip)
  build/lib/libmymath.so     you build this in step 1        (plays rocm-10.1.0/lib/)
```

The header declares one function, `int mymath_add(int a, int b);`. `main.cpp` includes the header and prints `mymath_add(2, 3)`.

Type every command below yourself, from inside `demo/`. `g++` does not create output directories, so make them first:

```
$ cd demo
$ mkdir -p build/lib
```

### Step 1: build the library

```
$ g++ -c -fPIC mymath/src/mymath.cpp -Imymath/include -o build/mymath.o
$ g++ -shared build/mymath.o -o build/lib/libmymath.so
$ nm -DC --defined-only build/lib/libmymath.so
00000000000010f9 T mymath_add(int, int)
```

`-fPIC` produces code that works at whatever address it gets loaded (required for a `.so`). `-shared` produces a `.so` instead of an executable. `nm -D` lists the functions the library offers.

### Step 2: compile the app (needs the header, so `-I`)

```
$ g++ -c app/main.cpp -o build/main.o
app/main.cpp:3:10: fatal error: mymath.h: No such file or directory
$ g++ -c app/main.cpp -Imymath/include -o build/main.o
```

Compiling needs only the header. The library does not have to exist yet.

### Step 3: link the app (needs the library, so `-L` and `-l`)

```
$ g++ build/main.o -o build/app_dynamic
main.cpp:(.text+0x34): undefined reference to `mymath_add(int, int)'
$ g++ build/main.o -lmymath -o build/app_dynamic
/usr/bin/ld: cannot find -lmymath: No such file or directory
$ g++ build/main.o -Lbuild/lib -lmymath -o build/app_dynamic
```

Each flag fixes exactly one error: no `-l` means nobody provides `mymath_add`; `-l` without `-L` means the linker does not know where to look.

Normally you do steps 2 and 3 in one command, which is the shape of the HIP line:

```
g++ app/main.cpp -Imymath/include -Lbuild/lib -lmymath -o build/app_dynamic
```

### Step 4: run it (the loader searches again)

```
$ readelf -d build/app_dynamic | grep -E "NEEDED|RUNPATH"
 (NEEDED)   Shared library: [libmymath.so]
 (NEEDED)   Shared library: [libstdc++.so.6]
 (NEEDED)   Shared library: [libc.so.6]
$ ./build/app_dynamic
./build/app_dynamic: error while loading shared libraries: libmymath.so: cannot open shared object file: No such file or directory
$ ldd build/app_dynamic | grep mymath
	libmymath.so => not found
```

This is the part that surprises everyone. The linker did **not** copy the library in and did **not** remember `build/lib`. It only wrote the *name* `libmymath.so` into the executable (`NEEDED`). At run time the loader has to find that name by itself, and it looks in this order:

1. directories in `LD_LIBRARY_PATH`
2. directories stored in the executable (`RUNPATH`, also called rpath)
3. system directories (`/lib`, `/usr/lib`, ...)

So there are two fixes:

```
--- fix A: tell the loader at run time
$ LD_LIBRARY_PATH=build/lib ./build/app_dynamic
2 + 3 = 5

--- fix B: store the directory in the executable at link time (rpath)
$ g++ build/main.o -Lbuild/lib -lmymath -Wl,-rpath,$PWD/build/lib -o build/app_rpath
$ readelf -d build/app_rpath | grep RUNPATH
 (RUNPATH)  Library runpath: [/scratch/anupsing/migraphx/aks_Agent_Memory/linking-and-loading/demo/build/lib]
$ ./build/app_rpath
2 + 3 = 5
```

**What fix B does.** Fix A works, but you have to say it on every run. Fix B says it once, at link time: the linker writes the directory *into the executable file*, and the loader reads it from there on every run. The executable now carries two notes for the loader:

```
NEEDED   libmymath.so                    what to load     (came from -lmymath)
RUNPATH  /scratch/.../demo/build/lib     where to look    (came from -rpath)
```

`app_dynamic` has only the first note. That is why its loader knew what it wanted but not where to look.

Reading `-Wl,-rpath,$PWD/build/lib` piece by piece:

| Piece | Meaning |
|---|---|
| `-Wl,` | Capital W, lowercase L (for **l**inker), comma. Not the digit 1. It means "g++, hand the rest to the linker". The commas become spaces, so the linker receives `-rpath <dir>`. |
| `-rpath <dir>` | "linker, write `<dir>` into the executable as a RUNPATH note" |
| `$PWD` | the shell replaces this with the current directory, so the note holds a full path. A relative path is looked up from wherever you start the program (checked: with `-Wl,-rpath,build/lib` it runs from `demo/` but fails from `demo/build/`). |

Why name the same directory twice, once in `-L` and once in `-rpath`? `-L` is for the linker, now, and is then forgotten. `-rpath` is a message for the loader, later. The linker does not assume they are the same place, because the program may be run on a different machine than it was built on.

Two things to try:

- `strings build/app_rpath | grep build/lib` shows the path sitting inside the file as plain text.
- `mv build/lib build/lib2`, then `./build/app_rpath` fails again: the note still points at the old place. Undo with `mv build/lib2 build/lib`.

With `-Wl,-rpath,'$ORIGIN/lib'` the note means "the `lib` folder next to the executable", so the whole folder can be moved (checked: it still runs after copying `build/` elsewhere).

## Your question: one full executable, or a small one plus the library?

Both are possible. That is the difference between a **static** library (`.a`) and a **shared** library (`.so`).

Step 1 built only the `.so`. The static library is a separate step, and you must run it yourself. Nothing above creates `libmymath.a`.

### Step 5: build the static library (`ar`)

```
$ ar rcs build/lib/libmymath.a build/mymath.o
$ ls -l build/lib
```

`ar` is the archiver. It does not compile or link anything: it packs existing `.o` files into one file, the `.a`. The flags:

| Flag | Meaning |
|---|---|
| `r` | insert `build/mymath.o` into the archive, replacing an older copy of it |
| `c` | create the archive if it does not exist, without a warning |
| `s` | write an index of the function names inside, so the linker can find `mymath_add` quickly |

`libmymath.a` now contains `mymath.o` and nothing else: no `.so`, no executable. You can check with `ar t build/lib/libmymath.a`, which lists the members (`mymath.o`).

Then the static executables:

```
$ g++ build/main.o build/lib/libmymath.a -o build/app_static_mymath       # copy libmymath in
$ g++ -static build/main.o build/lib/libmymath.a -o build/app_static_all  # copy everything in, libc too
$ ldd build/app_static_all
	not a dynamic executable
$ ls -l build                                                             # compare the sizes
```

| Executable | Size | Needs at run time |
|---|---|---|
| `app_dynamic`, `app_rpath` | 16 KB | `libmymath.so` + system libs |
| `app_static_mymath` | 16 KB | system libs only |
| `app_static_all` | 2.3 MB | nothing |

- **Shared (`.so`)**: the executable stays small and holds only the library's name. The library must be findable at run time. Many programs share one copy, and you can update the library without relinking.
- **Static (`.a`)**: the library's code is copied into the executable. Nothing to find at run time, but the executable grows and must be relinked to pick up a library fix.

`libmymath` is tiny, so copying it in costs nothing. The 2.3 MB is libstdc++ and libc.

When a directory holds both `libmymath.so` and `libmymath.a`, `-lmymath` picks the `.so`. That is why the static builds above name the `.a` file directly.

## Compiler, linker, loader: follow one call

To tell the three apart, follow the single call `mymath_add(2, 3)` and ask one question at each stage: **who knows the function's address?** (Run these from `demo/` once you have built everything above.)

```
$ nm -C build/main.o | grep mymath
                 U mymath_add(int, int)      <- after the compiler:      address unknown
$ nm -C build/app_static_mymath | grep mymath
00000000000011cb T mymath_add(int, int)      <- after the linker (.a):   address filled in
$ nm -C build/app_dynamic | grep mymath
                 U mymath_add(int, int)      <- after the linker (.so):  still unknown
```

`U` = "used here, defined somewhere else". `T` = "the code is in this file, at this address".

**Compiler** (`main.cpp` → `main.o`). The header gives only the *declaration*: name, argument types, return type. That is enough to write a `call` instruction, but not enough to know where to jump, because the function's body (the *definition*) lives in `mymath.cpp`. So the compiler leaves the address blank: `U`.

**Linker** (`main.o` + libraries → executable; runs once, as the last part of the `g++ ... -o app` command). Its job is to fill those blanks.

- Given `libmymath.a`: it copies the function's machine code into the executable and fills in the address. The job is finished: `T`.
- Given `libmymath.so`: it only *checks* that the library offers `mymath_add` (if not: `undefined reference`). It copies nothing. It writes the note `NEEDED libmymath.so` into the executable and leaves the blank: still `U`.

**Loader** (runs every time you start the program, before `main`). It reads the `NEEDED` notes, finds each file on disk, puts it into the process's memory, and only now fills the blank with the real address:

```
$ LD_DEBUG=libs,bindings ./build/app_rpath 2>&1 | grep -E "find library=libmymath|mymath_add"
  find library=libmymath.so [0]; searching
  binding file ./build/app_rpath [0] to .../demo/build/lib/libmymath.so [0]: normal symbol `_Z10mymath_addii'
```

(`_Z10mymath_addii` is how `mymath_add(int, int)` is spelled inside object files.)

So **the loader is the second half of linking, postponed until the program starts.** With a `.so` it has to be postponed: the function's code is not in the executable, and its address in memory does not exist until the library is loaded. With a `.a` there is nothing left to postpone, so the loader never looks for `libmymath` at all.

| | Compiler | Linker | Loader |
|---|---|---|---|
| Runs | at build, once per `.cpp` | at build, once per executable | at every start of the program |
| Reads | `main.cpp`, `mymath.h` | `main.o`, `libmymath.so` or `.a` | the executable, `libmymath.so` |
| Learns about `mymath_add` | how to call it | which library has it | where it is in memory |
| Flags | `-I` | `-L`, `-l` | `LD_LIBRARY_PATH`, rpath |

Why two searches: the linker runs on the build machine today; the loader runs wherever and whenever the program is started, and the `.so` may sit in a different directory there, or be a newer version. Exercise 2 below shows this directly: change the library, rebuild only the `.so`, do **not** relink, and `app_rpath` prints the new result (the loader fetched the new code) while `app_static_mymath` prints the old one (the linker had copied the old code in).

## Back to the HIP line

| Piece | Meaning |
|---|---|
| `-L/scratch/.../rocm-10.1.0/lib` | also search this directory for libraries |
| `-lamdhip64` | link `libamdhip64.so` (the HIP runtime: `hipMalloc`, `hipMemcpy`, launches) |
| no `-I` | `clang++ -x hip` adds `rocm-10.1.0/include` by itself |

For HIP the answer to "full or small" is already decided: the tarball ships `libamdhip64.so` only, no `.a`. `vector_add` is 27 KB; `libamdhip64.so` is 28 MB and pulls in more (`libLLVM`, `libclang-cpp`, ...).

Checked on the real `vector_add`:

```
$ readelf -d vector_add | grep -E "NEEDED|RUNPATH"
 (RUNPATH)  Library runpath: [/scratch/anupsing/migraphx/rocm-10.1.0/lib]
 (NEEDED)   Shared library: [libamdhip64.so.7]
 ...
```

Two things to notice:

1. **There is a RUNPATH although the command has no `-rpath`.** `clang++ -x hip` adds `-rpath <rocm>/lib` and `libamdhip64.so` to the link by itself (visible with `clang++ ... -###`). So `./vector_add` runs even with `LD_LIBRARY_PATH` unset, and on this toolchain the build also succeeds without `-L... -lamdhip64`. Writing them is still clearer. Plain `g++` does none of this for you, as the demo shows.
2. **The recorded name is `libamdhip64.so.7`, not `libamdhip64.so`.** `libamdhip64.so` is a symlink used at link time. The library carries its own versioned name (its *SONAME*) and the linker records that. `libmymath.so` has no SONAME, so its file name was recorded.

## Cheat sheet

| I see | It means | Fix |
|---|---|---|
| `fatal error: x.h: No such file or directory` | compiler can't find the header | `-I<dir with x.h>` |
| `undefined reference to 'foo'` | no library given that has `foo`, or it is given too early | add `-l<name>` **after** the files that use it |
| `cannot find -lfoo` | linker can't find `libfoo.so` / `libfoo.a` | `-L<dir with libfoo.so>` |
| `error while loading shared libraries: libfoo.so` | loader can't find it at run time | `LD_LIBRARY_PATH=<dir>`, or relink with `-Wl,-rpath,<dir>` |

Order matters: `g++ -Lbuild/lib -lmymath build/main.o` fails with `undefined reference` (checked). Put libraries last.

Tools: `nm -DC lib.so` (what a library offers), `readelf -d exe | grep -E "NEEDED|RUNPATH"` (what an executable asks for), `ldd exe` (what the loader would actually pick).

## Exercises

1. Run `LD_LIBRARY_PATH=build/lib ldd build/app_dynamic` and compare with plain `ldd build/app_dynamic`.
2. Change `mymath_add` to return `a + b + 100`, rebuild **only** `libmymath.so` (the two step-1 commands), and run `app_rpath` and `app_static_mymath` again. Which one changed, and why?
3. In `hip-lessons/01_first_kernel`, run `ldd vector_add | grep amdhip`. Which of the three loader rules found it?
