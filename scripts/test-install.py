"""在临时用户目录中验证安装、只读检查和 Skill 链接恢复。"""

import os
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(home, *, check=False, no_backup=False, success=True):
    if os.name == "nt":
        flags = "-Check" if check else "-NoBackup" if no_backup else ""
        command = [
            "pwsh", "-NoProfile", "-Command",
            "Set-Variable HOME $env:HOME -Force -ErrorAction Stop; "
            f"& ./scripts/install.ps1 {flags}; exit $LASTEXITCODE",
        ]
    else:
        command = ["./scripts/install.sh"]
        if check:
            command.append("--check")
        if no_backup:
            command.append("--no-backup")
    result = subprocess.run(command, cwd=ROOT, env=dict(os.environ, HOME=str(home)),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode != (0 if success else 1):
        raise AssertionError(result.stdout.decode(errors="replace"))


def test_install(home):
    config = home / ".codex" / "config.toml"
    source = ROOT / "skills" / "restate" / "SKILL.md"
    links = [home / base / "skills" / "restate" for base in (".agents", ".claude")]
    run(home)
    assert not config.exists()
    for link in links:
        assert link.is_symlink() and (link / "SKILL.md").samefile(source)

    original = b'# personal settings\nmodel = "custom"\n'
    config.write_bytes(original)
    run(home, check=True)
    link = links[0]
    link.unlink()
    link.write_bytes(b"personal file")
    run(home, check=True, success=False)
    assert link.read_bytes() == b"personal file"
    run(home)
    assert (link / "SKILL.md").samefile(source)
    assert [p.read_bytes() for p in link.parent.glob("restate.bak.*")] == [b"personal file"]
    link.unlink()
    link.write_bytes(b"temporary conflict")
    run(home, no_backup=True)
    run(home)
    run(home, check=True)
    assert [p.read_bytes() for p in link.parent.glob("restate.bak.*")] == [b"personal file"]
    assert config.read_bytes() == original
    assert not list(config.parent.glob("config.toml.bak.*"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        test_install(Path(directory))
    print("安装验证通过")
