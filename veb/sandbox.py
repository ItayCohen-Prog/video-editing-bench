"""One persistent work directory, a new isolated process tree per tool call."""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .common import BASE, write


class InfrastructureError(RuntimeError):
    pass


def execute(root, media, argv, timeout, agent=None, oracle=False, kit=True):
    bwrap = shutil.which("bwrap")
    limit = shutil.which("prlimit")
    if not bwrap or not limit:
        raise InfrastructureError("Linux Bubblewrap and util-linux prlimit required")
    args = [
        limit,
        "--as=2147483648",
        "--fsize=67108864",
        "--nofile=256",
        "--core=0",
        "--",
        bwrap,
        "--unshare-all",
        "--unshare-user",
        "--die-with-parent",
        "--disable-userns",
        "--new-session",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/work",
        "--setenv",
        "TMPDIR",
        "/work",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--ro-bind",
        "/usr",
        "/usr",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--ro-bind",
        str(root / "brief.json"),
        "/input/brief.json",
        "--bind",
        str(root / "work"),
        "/work",
        "--chdir",
        "/work",
    ]
    for item in sorted(media.resolve().iterdir()):
        args += ["--ro-bind", str(item), "/input/" + item.name]
    for path in ["/bin", "/lib", "/lib64"]:
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    # On Debian, FFmpeg may reach BLAS and LAPACK through symlinks in
    # /etc/alternatives. Recreate only links into the already mounted /usr/lib.
    for link in Path("/etc/alternatives").glob("lib*.so*"):
        if link.is_symlink() and (target := link.resolve()).is_relative_to("/usr/lib"):
            args += ["--symlink", str(target), str(link)]
    if kit:
        args += ["--ro-bind", str(BASE / "render.py"), "/kit/render.py"]
    if agent:
        args += ["--ro-bind", str(agent.resolve()), "/agent"]
    if oracle:
        args += ["--ro-bind", str(root / "answer.json"), "/answer.json"]
    if argv[0] == "baseline":
        args += ["--ro-bind", str(BASE / "baseline.py"), "/kit/baseline.py"]
        if argv[1] == "signal":
            args += ["--ro-bind", str(BASE / "recover.py"), "/kit/recover.py"]
        argv = ["python3", "/kit/baseline.py", argv[1]]
    # Keep logs outside the mount. RLIMIT_FSIZE applies to this file too.
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            [*args, "--remount-ro", "/", "--", *argv],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env={"PATH": "/usr/bin:/bin"},
        )
        try:
            code = proc.wait(timeout=timeout)
        except BaseException:
            if proc.poll() is None:
                proc.kill()  # death of the outer bwrap tears down the PID namespace
            proc.wait()
            raise
        log.seek(0)
        output = log.read(12000).decode(errors="replace")
    if code and output.startswith("bwrap:"):
        raise InfrastructureError(output)
    return code, output


def collect(work, dest):
    files = {"edit.mp4": 32 * 1024**2, "edit.srt": 32768, "plan.json": 32768}
    for name, limit in files.items():
        path = work / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            continue
        shutil.copyfile(path, dest / name)


def attempt(media, case, dest, editor, seconds, agent=None, driver=None, kit=True):
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="veb-") as tmp:
        root = Path(tmp)
        (root / "work").mkdir()
        write(root / "brief.json", case["brief"])
        start = time.monotonic()
        cost = 0.0
        usage = {}
        try:
            if driver:
                from .driver import converse

                code, output, cost, usage = converse(driver, root, media, start + seconds, kit)
            elif agent:
                code, output = execute(
                    root, media, ["/bin/sh", "/agent/run.sh"], seconds, agent, kit=kit
                )
                cost = None
            elif editor == "oracle":
                write(root / "answer.json", case["key"])
                code, output = execute(
                    root, media, ["python3", "/kit/render.py", "/answer.json"], seconds, oracle=True
                )
            else:
                code, output = execute(root, media, ["baseline", editor], seconds)
            status = "timeout" if code is None else ("ok" if code == 0 else "exit")
        except subprocess.TimeoutExpired:
            status, code, output = "timeout", None, "Wall time exceeded"
            if driver:
                cost = None
        elapsed = time.monotonic() - start
        (dest / "agent.log").write_text(output)
        if status == "ok":
            collect(root / "work", dest)
        return {
            "status": status,
            "exit": code,
            "seconds": round(elapsed, 3),
            "cost_usd": cost,
            "usage": usage,
        }
