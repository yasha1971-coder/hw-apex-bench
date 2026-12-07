#!/usr/bin/env python3
"""Build a networkless guest using the host kernel ABI and pinned runtime tools."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def build(work, source, prior):
    root = work / "boot-root"
    root.mkdir(exist_ok=True)

    def install(path, dest=None):
        source_path = Path(path)
        name = Path(dest) if dest else source_path
        location = root / str(name).lstrip("/")
        location.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, location)
        return location

    for folder in ("bin", "usr/bin", "dev", "proc", "sys/fs/cgroup", "data", "exchange", "etc", "run", "tmp"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    install(source / "guest-init.sh", "/init").chmod(0o755)
    install("/bin/busybox")
    (root / "etc/passwd").write_text("root:x:0:0:root:/root:/bin/sh\n")
    (root / "etc/group").write_text("root:x:0:\n")
    stdlib = Path("/usr/lib/python3.10")
    shutil.copytree(stdlib, root / "usr/lib/python3.10", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    package_dir = Path("/usr/lib/python3/dist-packages")
    modules = sorted(package_dir.glob("libnbdmod*.so"))
    if len(modules) != 1:
        raise ValueError("the installed Python libnbd module is ambiguous")
    install(package_dir / "nbd.py")
    install(modules[0])
    binaries = {
        Path("/usr/bin/python3.10"): "/usr/bin/python3.10",
        Path("/usr/bin/nbdkit"): "/usr/bin/nbdkit",
        Path("/usr/bin/fusermount3"): "/usr/bin/fusermount3",
        Path("/usr/lib/x86_64-linux-gnu/nbdkit/plugins/nbdkit-file-plugin.so"): "/usr/bin/raw.so",
        prior / "tools/usr/bin/nbdfuse": "/usr/bin/nbdfuse",
        work / "ace-cold.so": "/usr/bin/ace-cold.so",
        work / "zstd-cold.so": "/usr/bin/zstd-cold.so",
    }
    for path, dest in binaries.items():
        install(path, dest)
    deps = set()
    native = [*binaries, *modules, *(p for p in (stdlib / "lib-dynload").glob("*.so"))]
    for binary in native:
        output = subprocess.check_output(["ldd", binary], text=True)
        if "not found" in output:
            raise RuntimeError(f"unresolved dependency: {binary}\n{output}")
        for line in output.splitlines():
            path = re.match(r"^\s*(?:\S+ => )?(/\S+)", line)
            if path:
                deps.add(path[1])
    for path in sorted(deps):
        install(path)
    command = []
    seen = set()
    for module in ("virtio_pci", "virtio_blk", "fuse", "ext4", "9p", "9pnet_virtio"):
        output = subprocess.check_output(["modprobe", "--show-depends", module], text=True)
        for line in output.splitlines():
            fields = line.split()
            if fields[0] == "insmod" and fields[1] not in seen:
                seen.add(fields[1])
                install(fields[1])
                command.append(" ".join(fields))
    (root / "module-load.sh").write_text("\n".join(command) + "\n")
    file_list = b"\0".join(os.fsencode(str(p.relative_to(root))) for p in sorted(root.rglob("*"))) + b"\0"
    with (work / "initramfs.cpio").open("wb") as stream:
        subprocess.run(["cpio", "--null", "-o", "-H", "newc", "--owner=0:0"],
                       input=file_list, stdout=stream, cwd=root, check=True)
    kernel = Path("/boot/vmlinuz-" + os.uname().release)
    with (work / "vmlinuz").open("wb") as stream:
        subprocess.run(["sudo", "-n", "cat", kernel], stdout=stream, check=True)


if __name__ == "__main__":
    build(*(Path(arg).resolve() for arg in sys.argv[1:]))
