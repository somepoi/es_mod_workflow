import argparse
import json
from pathlib import Path
import sys
import time


# Порядок битов из TagDialog::initTagsForSelectedWorkshopApp для БЛ.
GROUPS = {
    "PrevCharactersTags": (
        "Alisa", "Lena", "Slavya", "Ulyana", "Yulya", "Miku", "Zhenya", "Olga Dmitrievna",
        "Semyon", "Electronik", "Shurik", "Masha", "Viola", "Pioneer", "New character",
    ),
    "PrevGenresTags": (
        "Sci-fi", "Mystic", "Slice of life", "Romance", "Comedy", "Mystery",
        "Drama", "Action", "Horror", "Trash", "Adventure", "Thriller",
    ),
    "PrevModTypesTags": ("Linear", "Variative", "Technical"),
    "PrevLikesDislikesTags": ("Likes bombing", "Dislikes bombing"),
    "PrevModerationTags": ("Awaiting moderation",),
}

TAG_MAP = {
    "Алиса": "Alisa",
    "Лена": "Lena",
    "Славя": "Slavya",
    "Ульяна": "Ulyana",
    "Юля": "Yulya",
    "Мику": "Miku",
    "Женя": "Zhenya",
    "Ольга Дмитриевна": "Olga Dmitrievna",
    "Семён": "Semyon",
    "Семен": "Semyon",
    "Электроник": "Electronik",
    "Шурик": "Shurik",
    "Маша": "Masha",
    "Виола": "Viola",
    "Пионер": "Pioneer",
    "Новый персонаж": "New character",
    "Фантастика": "Sci-fi",
    "Мистика": "Mystic",
    "Повседневность": "Slice of life",
    "Романтика": "Romance",
    "Комедия": "Comedy",
    "Детектив": "Mystery",
    "Драма": "Drama",
    "Экшн": "Action",
    "Хоррор": "Horror",
    "Трэш": "Trash",
    "Приключения": "Adventure",
    "Триллер": "Thriller",
    "Линейный": "Linear",
    "С выборами": "Variative",
    "Технический": "Technical",
}


def normalize(tags):
    if not isinstance(tags, list):
        raise ValueError("Теги должны быть списком строк")
    selected = {}
    for tag in tags:
        if not isinstance(tag, str) or any(c in tag for c in ",\r\n\0"):
            raise ValueError(f"Недопустимый тег .tagsHistory: {tag!r}")
        tag = tag.strip()
        if tag:
            selected[TAG_MAP.get(tag, tag)] = None
    known = [tag for group in GROUPS.values() for tag in group if tag in selected]
    return known + [tag for tag in selected if tag not in known]


def finalize(item, content, current, stored=None):
    current = normalize(current)
    requested = item["tags"]
    tags = current if requested is None else normalize(requested)
    item["tags"] = tags
    previous = current
    if current == tags and stored and any(key in stored for key in GROUPS):
        # ESCU восстанавливает теги из масок Steam, если теги не редактировали.
        previous = [
            tag for key, group in GROUPS.items()
            for bit, tag in enumerate(group) if int(stored.get(key, "0"), 0) & (1 << bit)
        ]
    masks = {
        key: hex(sum(1 << bit for bit, tag in enumerate(group) if tag in previous))
        for key, group in GROUPS.items()
    }
    language = item.get("single_language")
    if language is None:
        language = (stored or {}).get("SingleLanguage", "") if not item.get("localizations") else ""
    if language and language != "english":
        item["localizations"] = {language: {"title": item["title"], "description": item["description"]}}
    item["key_values"] = {
        **masks, "LastTagsTimestampUpdated": str(int(time.time())),
        "SingleLanguage": language,
    }
    history = f"Previous tags: {','.join(previous)}\r\n Current tags: {','.join(tags)}"
    (content / ".tagsHistory").write_bytes(history.encode("utf-8"))
    if current != tags:
        item["changenote"] += (
            "\n[b]Tags updated/synchronized from ESMU[/b]"
            f"\n[u]Previous tags:[/u] {', '.join(previous)}"
            f"\n[u]Current tags:[/u] {', '.join(tags)}"
        )


def quote(value):
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'


def write_vdf(item, content, preview, output):
    fields = {key: item[key] for key in (
        "appid", "publishedfileid", "visibility", "title", "description", "changenote",
    )}
    # Новый предмет остаётся скрытым до записи метаданных.
    if not item["publishedfileid"]:
        fields["visibility"] = 2
    fields.update(contentfolder=content, previewfile=preview)
    lines = ['"workshopitem"', '{']
    lines.extend(f'  "{key}" {quote(value)}' for key, value in fields.items())
    (output / "workshop.vdf").write_text("\n".join([*lines, '}', '']), encoding="utf-8")


def prepare_submission(bundle):
    item = json.loads((bundle / "item.json").read_text(encoding="utf-8"))
    state = json.load(sys.stdin)
    if state["publishedfileid"] != item["publishedfileid"]:
        raise ValueError("ID предмета не совпадает с ответом Steam")
    if Path(item["previewfile"]).name != item["previewfile"]:
        raise ValueError("Превью должно лежать в корне пакета")
    finalize(item, bundle / "build", state["tags"], state["key_values"])
    write_vdf(item, bundle / "build", bundle / item["previewfile"], bundle)
    (bundle / "submit.json").write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Собрать историю и метаданные ESCU без публикации")
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    prepare_submission(args.bundle.resolve())
