"""Run go_test_bin with staged APT runtime shared libraries on LD_LIBRARY_PATH."""

import os
import pathlib
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(f"usage: {sys.argv[0]} <go-test-binary> [args...]", file=sys.stderr)
        return 2

    test_bin = pathlib.Path(sys.argv[1]).resolve()
    extra_args = sys.argv[2:]

    runfiles_candidates = []
    for env_var in ("RUNFILES_DIR", "TEST_SRCDIR"):
        val = os.environ.get(env_var)
        if val:
            runfiles_candidates.append(pathlib.Path(val))
    sibling_runfiles = pathlib.Path(f"{test_bin}.runfiles")
    if sibling_runfiles.is_dir():
        runfiles_candidates.append(sibling_runfiles)

    runtime_dirs = set()
    for root in runfiles_candidates:
        apt_runtime = root / "_main" / "_solib_k8" / "apt" / "runtime"
        if not apt_runtime.is_dir():
            continue
        for dirpath, _dirnames, filenames in os.walk(apt_runtime, followlinks=True):
            if any(".so" in name for name in filenames):
                runtime_dirs.add(dirpath)

    env = os.environ.copy()
    if runtime_dirs:
        existing = env.get("LD_LIBRARY_PATH", "")
        parts = sorted(runtime_dirs)
        if existing:
            parts.append(existing)
        env["LD_LIBRARY_PATH"] = ":".join(parts)

    os.execve(str(test_bin), [str(test_bin), *extra_args], env)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
