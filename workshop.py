import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from md2steam import markdown_to_steam_bbcode

import escu
import autoinit


def values(config, key):
    items = config.get(key)
    if items is None:
        return []
    if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
        raise ValueError(f"{key} должен быть списком строк")
    return [item for item in items if item]


def change_note(config):
    changelog = Path("CHANGELOG.md")
    if changelog.is_file():
        text = changelog.read_text(encoding="utf-8-sig")
        sections = re.split(r"(?m)(?=^## [0-9])", text, maxsplit=2)
        if len(sections) > 1 and re.search(r"\d+\.\d+", sections[1].splitlines()[0]):
            return sections[1].rstrip()
    return config.get("changenote") or ""


def find_preview(config):
    if config.get("previewfile"):
        return Path(config["previewfile"]).resolve(strict=True)
    for ext in ("jpg", "jpeg", "png", "webp", "gif"):
        path = Path("preview." + ext)
        if path.is_file():
            return path.resolve()
    raise ValueError("Укажите previewfile или положите preview.jpg/jpeg/png/webp/gif в корень мода")


def metadata(config):
    published = config.get("publishedfileid")
    fields = {
        "appid": int(config["appid"]),
        "publishedfileid": 0 if published in (None, "", "null") else int(published),
        "visibility": int(config["visibility"]),
        "title": config["title"],
        "description": markdown_to_steam_bbcode(Path("README.md").read_text(encoding="utf-8-sig")),
        "changenote": str(change_note(config)),
    }
    if fields["appid"] <= 0 or not 0 <= fields["publishedfileid"] < 2**64:
        raise ValueError("Некорректный appid или publishedfileid")

    keys = ("heroes", "genres", "mod_type", "tags")
    tags = [tag for key in keys for tag in values(config, key)]
    fields["tags"] = escu.normalize(tags) if any(config.get(key) is not None for key in keys) else None
    return fields


def prepare(config, source, output):
    project = str(config["project_name"])
    if project in ("", ".", "..", "null", "None", ".tagsHistory") or "/" in project or "\\" in project:
        raise ValueError("Некорректный project_name")
    if output.is_relative_to(source.resolve()):
        raise ValueError("Разместите пакет Мастерской вне папки мода")
    preview = find_preview(config)
    item = metadata(config)
    if item["appid"] != 331470:
        raise ValueError("Для Бесконечного лета укажите appid 331470")
    # Лимит ES_Content_Uploader в ItemInformation::applyPreviewPath.
    if not preview.is_file() or not 0 < preview.stat().st_size <= 1024 * 1024:
        raise ValueError("Для ESCU нужно непустое превью размером до 1 МиБ")

    content = output / "build"
    mod = content / project
    excludes = ["/.git", "/game_files", "/build", "/output/", "/.tagsHistory", "/autoinit_cache.json",
                "/" + autoinit.VERSION_FILE, *values(config, "exclusions")]
    content.mkdir(parents=True, exist_ok=False)
    subprocess.run([
        "rsync", "-a", *(f"--exclude={pattern}" for pattern in excludes),
        "--", str(source.resolve()) + "/", mod,
    ], check=True)
    if any(path.is_symlink() for path in mod.rglob("*")):
        raise ValueError("Пакет Мастерской не должен содержать символические ссылки")
    if str(config.get("without_sources")).lower() == "true":
        for script in mod.rglob("*.rpy"):
            if not script.with_suffix(".rpyc").is_file():
                raise ValueError(f"Нет скомпилированного сценария для {script.relative_to(mod)}")
            script.unlink()
    if not any(path.is_file() for path in mod.rglob("*")):
        raise ValueError("После применения exclusions папка мода пуста")

    item["previewfile"] = "preview" + preview.suffix.lower()
    item["single_language"] = config.get("single_language")
    item["localizations"] = config.get("localizations") or {}
    if item["single_language"] and item["localizations"]:
        raise ValueError("Укажите либо single_language, либо localizations")
    if config.get("previous_tags") is not None:
        item["previous_tags"] = values(config, "previous_tags")
    shutil.copyfile(preview, output / item["previewfile"])
    (output / "item.json").write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Скомпилированная папка мода")
    parser.add_argument("--output", type=Path, required=True, help="Новая папка для пакета Мастерской")
    args = parser.parse_args()
    settings = json.loads(subprocess.check_output(
        ["yq", "eval", "-o=json", ".", os.environ["STEAM_CONFIG_PATH"]]
    ))
    prepare(settings, args.source, args.output.resolve())
