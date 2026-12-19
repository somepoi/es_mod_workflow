import argparse
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import tokenize
from pathlib import Path


VERSION_FILE = ".autoinit-version"
RUNTIME_FILES = ("autoinit.rpy", "LICENSE")
STORE = re.compile(r"(?m)^[ \t]*init\s+(?:(-?\d+)\s+)?python\s+in\s+autoinit_store\s*:")
INIT = re.compile(r"(?m)^init\s+(?:(-?\d+)\s+)?python\b")
BASE = re.compile(r"(?m)^[ \t]*class\s+AutoInit\s*[:(]")
USES = re.compile(
    r"(?m)^[ \t]*(?:class\s+\w+\s*\(\s*(?:store\.)?autoinit_store\.AutoInit\b"
    r"|from\s+(?:store\.)?autoinit_store\s+import\b|(?:from\s+store\s+)?import\s+(?:store\.)?autoinit_store\b)"
)


def scripts(mod):
    for path in mod.rglob("*.rpy"):
        if path.is_symlink() or path.relative_to(mod).parts[0] in (".git", "output", "game_files"):
            continue
        data = path.read_bytes()
        if b"autoinit_store" in data:
            yield path, data.decode("utf-8-sig")


def isolate(mod, project):
    # Ren'Py объединяет одноимённые store из всех установленных модов.
    files = dict(scripts(mod))
    if not any(STORE.search(text) and BASE.search(text) for text in files.values()):
        return
    store = "autoinit_store_" + project.encode("utf-8").hex()
    for path, text in files.items():
        lines = io.StringIO(text).readlines()
        try:
            tokens = tokenize.generate_tokens(io.StringIO(text).readline)
            names = [t for t in tokens if t.type == tokenize.NAME and t.string == "autoinit_store"]
        except (tokenize.TokenError, IndentationError) as error:
            raise ValueError(f"Не удалось разобрать {path.relative_to(mod)} для autoinit") from error
        for token in reversed(names):
            row, col = token.start
            line = lines[row - 1]
            lines[row - 1] = line[:col] + store + line[token.end[1]:]
        if names:
            path.write_bytes("".join(lines).encode("utf-8"))


def dependency(mod, force=False):
    marker = mod / VERSION_FILE
    if marker.is_symlink():
        raise ValueError(f"{VERSION_FILE} не должен быть символической ссылкой")
    needed = force or marker.is_file()
    providers = []
    consumers = []
    for path, text in scripts(mod):
        # В autoinit.rpy могут лежать только настройки мода.
        if STORE.search(text) and BASE.search(text):
            providers.append(path.relative_to(mod))
        for use in USES.finditer(text):
            needed = True
            if not re.search(r"(?m)^\s*init\s+offset\b", text):
                priorities = INIT.findall(text, 0, use.start())
                if priorities and priorities[-1]:
                    line = text.count("\n", 0, use.start()) + 1
                    consumers.append((path.relative_to(mod), line, int(priorities[-1])))
    if len(providers) > 1:
        raise ValueError("Несколько копий autoinit: " + ", ".join(map(str, providers)))
    if providers:
        print(f"Мод уже содержит autoinit в {providers[0]}. Оставляем авторскую версию.")
        return None, []
    if not needed:
        return None, []
    version = marker.read_text(encoding="utf-8-sig").strip() if marker.is_file() else "latest"
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}", version):
        raise ValueError(f"В {VERSION_FILE} укажите тег релиза autoinit или latest")
    return version, consumers


def download(version, folder):
    if version == "latest":
        release = subprocess.check_output([
            "curl", "-fsSL", "--retry", "3", "-o", "/dev/null", "-w", "%{url_effective}",
            "https://github.com/somepoi/autoinit/releases/latest",
        ], text=True)
        version = release.rsplit("/", 1)[-1]
        if "/releases/tag/" not in release or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}", version):
            raise ValueError("Не удалось определить последний релиз somepoi/autoinit")
    print(f"Используется somepoi/autoinit {version}", flush=True)
    archive = folder / "release.tar.gz"
    subprocess.run([
        "curl", "-fsSL", "--retry", "3", "-o", archive,
        f"https://codeload.github.com/somepoi/autoinit/tar.gz/refs/tags/{version}",
    ], check=True)
    with tarfile.open(archive, "r:gz") as source:
        for entry in source:
            parts = entry.name.split("/")
            if len(parts) == 2 and parts[1] in RUNTIME_FILES and entry.isfile():
                with source.extractfile(entry) as src, (folder / parts[1]).open("xb") as dst:
                    shutil.copyfileobj(src, dst)


def install(mod, destination, *, force=False, local=None):
    version, consumers = dependency(mod, force)
    if not version:
        return False
    if destination.exists():
        raise ValueError(f"Папка {destination} уже занята. Не перезаписываем файлы мода.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = local or Path(tmp)
        if not local:
            download(version, folder)
        for name in RUNTIME_FILES:
            path = folder / name
            if path.is_symlink() or not path.is_file() or not path.stat().st_size:
                raise ValueError(f"В релизе autoinit отсутствует {name}")
        script = (folder / "autoinit.rpy").read_text(encoding="utf-8-sig")
        store = STORE.search(script)
        if not store or not BASE.search(script):
            raise ValueError("Не найдена библиотека autoinit_store.AutoInit")
        priority = int(store[1] or 0)
        for path, line, order in consumers:
            if order <= priority:
                raise ValueError(
                    f"{path}:{line} init {order} может выполниться раньше autoinit "
                    f"(init {priority}). Объявите подкласс в init {priority + 1} python: "
                    f"и создайте экземпляр после объявления."
                )
        destination.mkdir()
        for name in RUNTIME_FILES:
            shutil.copyfile(folder / name, destination / name)
        return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Установить autoinit для проверки мода")
    parser.add_argument("mod", type=Path)
    args = parser.parse_args()
    installed = install(args.mod, args.mod.parent / "autoinit")
    if installed and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print("Для ПК нужен отдельный [autoinit](https://github.com/somepoi/autoinit/releases/latest). "
                  "Добавьте его в обязательные предметы мода в Мастерской.\n", file=summary)
