#!/bin/bash
# -I / -L / -l and the run-time library search, one error at a time.
# Everything generated goes into build/ (safe to delete).
cd "$(dirname "$0")"
rm -rf build && mkdir -p build/lib
unset LD_LIBRARY_PATH

step() { echo; echo "=== $* ==="; }
# run: print a command, then run it. It must succeed.
run() { echo "\$ $1"; eval "$1" || { echo "UNEXPECTED FAILURE"; exit 1; }; }
# fail: print a command, then run it. It must fail (that is the lesson).
fail() { echo "\$ $1"; eval "$1" && { echo "UNEXPECTED SUCCESS"; exit 1; }; echo "(exit code $? -- expected failure)"; }

step "1. Library author: build libmymath.so (shared) and libmymath.a (static)"
run 'g++ -c -fPIC mymath/src/mymath.cpp -Imymath/include -o build/mymath.o'
run 'g++ -shared build/mymath.o -o build/lib/libmymath.so'
run 'ar rcs build/lib/libmymath.a build/mymath.o'
run 'nm -DC --defined-only build/lib/libmymath.so'

step "2. Compile the app: needs the HEADER -> -I"
fail 'g++ -c app/main.cpp -o build/main.o'
run 'g++ -c app/main.cpp -Imymath/include -o build/main.o'

step "3. Link the app: needs the LIBRARY -> -L (where) and -l (which)"
fail 'g++ build/main.o -o build/app_dynamic'
fail 'g++ build/main.o -lmymath -o build/app_dynamic'
run 'g++ build/main.o -Lbuild/lib -lmymath -o build/app_dynamic'

step "4. Run the app: the loader searches again, and -L was NOT remembered"
run 'readelf -d build/app_dynamic | grep -E "NEEDED|RUNPATH"'
fail './build/app_dynamic'
run 'ldd build/app_dynamic | grep mymath'
echo "--- fix A: tell the loader at run time"
run 'LD_LIBRARY_PATH=build/lib ./build/app_dynamic'
echo "--- fix B: bake the directory into the executable at link time (rpath)"
run 'g++ build/main.o -Lbuild/lib -lmymath -Wl,-rpath,$PWD/build/lib -o build/app_rpath'
run 'readelf -d build/app_rpath | grep -E "NEEDED|RUNPATH"'
run './build/app_rpath'

step "5. Static linking: copy the library INTO the executable"
echo "--- only libmymath is copied in; libc/libstdc++ stay shared"
run 'g++ build/main.o build/lib/libmymath.a -o build/app_static_mymath'
run './build/app_static_mymath'
run 'ldd build/app_static_mymath'
echo "--- everything is copied in: needs no .so at all"
run 'g++ -static build/main.o build/lib/libmymath.a -o build/app_static_all'
run './build/app_static_all'
fail 'ldd build/app_static_all'

step "6. Sizes in bytes"
run 'stat -c "%8s  %n" build/lib/* build/app_*'
