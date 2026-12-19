import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from string import Template
from zipfile import ZIP_DEFLATED, ZipFile

import autoinit


APP = Path("/app")
OUTPUT = Path("/output")
TOOL = APP / "ESTool"


def project_name(value):
    if not value or value in {".", "..", "ESTool", "config.py", "estool.log"} or any(
        c in value for c in '/\\":\n\r\0'
    ):
        raise ValueError(f"Недопустимое имя каталога проекта: {value!r}")
    return value


def check_files(root):
    # Ключ Google Drive может быть без расширения .json.
    key_name = Path(os.environ.get("DRIVE_KEY_NAME", "").replace("\\", "/")).name
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Ссылка вне состава мобильного порта: {path}")
        if not path.is_file():
            continue
        if path == root / "sa.json":
            raise ValueError("Перенесите sa.json за пределы папки мода")
        if path.suffix.lower() != ".json" and path.name != key_name:
            continue
        try:
            data = json.loads(path.read_bytes())
        except (ValueError, UnicodeError):
            continue
        if isinstance(data, dict) and data.get("type") == "service_account" and "private_key" in data:
            raise ValueError(f"Ключ Google Drive в папке мода: {path}")


def convert(name, work):
    android = project_name(os.environ.get("PROJECT_ANDROID") or name + "_android")
    if android == name:
        raise ValueError("PROJECT_ANDROID должен отличаться от PROJECT_NAME")
    source = APP / "source"
    mod = work / name
    (work / "ESTool").symlink_to(TOOL, target_is_directory=True)
    ignore = shutil.ignore_patterns(
        ".env*", ".git", ".github", "output", "ESTool", "docker-compose*.yml",
        "Dockerfile", "*.Dockerfile", ".dockerignore", name + ".zip", "autoinit_cache.json",
    )
    shutil.copytree(source, mod, symlinks=True,
                    ignore=lambda path, files: ignore(path, files) if Path(path) == source else [])
    check_files(mod)

    sprites = TOOL / "sprites_lol.rpy.disabled"
    if sprites.is_file():
        shutil.copyfile(sprites, TOOL / "sprites_lol.rpy")
    template = TOOL / "config.template.py"
    config = TOOL / "config.py"
    if template.is_file() and not config.exists():
        config = work / "config.py"
        config.write_text(Template(template.read_text(encoding="utf-8")).safe_substitute(
            PROJECT_NAME=name, PROJECT_ANDROID=android,
        ), encoding="utf-8")

    log = work / "estool.log"
    try:
        subprocess.run(
            [sys.executable, TOOL / "estool-1.001.py", "--keep-cwd", "-c", config, "--log", log],
            cwd=work, check=True,
        )
    finally:
        if log.exists():
            (OUTPUT / "ESTool").mkdir(exist_ok=True)
            shutil.copyfile(log, OUTPUT / "ESTool" / log.name)
            print("\n".join(log.read_text(encoding="utf-8").splitlines()[-20:]))

    converted = work / android
    if not converted.is_dir():
        raise ValueError(f"ESTool не создал папку {android}")
    # Подключаем библиотеку после ESTool, чтобы он не менял пути в её коде.
    local = Path("/autoinit")
    runtime = converted / "autoinit"
    if runtime.exists():
        runtime = converted / "autoinit_lib"
    autoinit.install(mod, runtime,
                     force=local.is_dir() or os.environ.get("INSTALL_AUTOINIT", "").lower() == "true",
                     local=local if local.is_dir() else None)
    autoinit.isolate(converted, name)
    (converted / autoinit.VERSION_FILE).unlink(missing_ok=True)
    check_files(converted)
    target = OUTPUT / name
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        staged = Path(tmp) / name
        shutil.copytree(converted, staged)
        if target.exists():
            shutil.rmtree(target)
        staged.rename(target)
    print(f"Мобильный порт готов: {target}")


def archive(name):
    mod = OUTPUT / name
    if not mod.is_dir() or mod.is_symlink():
        raise ValueError(f"Не найдена папка мода: {mod}")
    check_files(mod)
    target = OUTPUT / (name + ".zip")
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        pending = Path(tmp) / target.name
        with ZipFile(pending, "w", ZIP_DEFLATED) as result:
            for path in sorted(mod.rglob("*")):
                result.write(path, path.relative_to(OUTPUT))
        pending.replace(target)
    print(f"Архив готов: {target}")


if __name__ == "__main__":
    project = project_name(os.environ["PROJECT_NAME"])
    if sys.argv[1:] == ["archive"]:
        archive(project)
    else:
        with tempfile.TemporaryDirectory() as workdir:
            convert(project, Path(workdir))
        if os.environ.get("CREATE_ARCHIVE") == "1":
            archive(project)
