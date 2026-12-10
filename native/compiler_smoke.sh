#!/bin/sh
# End-to-end native compiler tests; no Python required.
set -eu
exe=$1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/program.aru" <<'ARU'
fn square(x)
    return x * x
end
fn fact(n)
    if n <= 1
        return 1
    end
    return n * fact(n - 1)
end
let i = 1
let total = 0
while i <= 5
    set total = total + square(i)
    set i = i + 1
end
if total == 55
    print "OK"
else
    print "ERRO"
end
print total
print fact(6)
print false and missing
print true or missing
print 3 < 2 < missing
print 1 < 2 < 3
print -3 // 2
print "Arandu" + "Lang"
ARU
printf 'OK\n55\n720\nFalse\nTrue\nFalse\nTrue\n-2\nAranduLang\n' > "$tmp/expected"
"$exe" run "$tmp/program.aru" > "$tmp/direct"
diff -u "$tmp/expected" "$tmp/direct"
"$exe" compile "$tmp/program.aru" -o "$tmp/program.arbc"
"$exe" vm "$tmp/program.arbc" > "$tmp/compiled"
diff -u "$tmp/expected" "$tmp/compiled"
printf 'if true\nprint 1\n' > "$tmp/invalid.aru"
if "$exe" run "$tmp/invalid.aru"; then exit 1; fi
printf 'fn f(x,x)\nreturn x\nend\n' > "$tmp/duplicate.aru"
if "$exe" run "$tmp/duplicate.aru"; then exit 1; fi
printf 'while true\nend\n' > "$tmp/loop.aru"
if "$exe" run "$tmp/loop.aru"; then exit 1; fi
cp "$tmp/program.aru" "$tmp/source-copy"
if "$exe" compile "$tmp/program.aru" -o "$tmp/program.aru"; then exit 1; fi
cmp "$tmp/program.aru" "$tmp/source-copy"
printf 'print 1 +\n' > "$tmp/invalid-expression.aru"
if "$exe" run "$tmp/invalid-expression.aru"; then exit 1; fi
printf '7 native compiler checks passed\n'
