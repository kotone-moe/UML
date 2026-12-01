"""Validate the report figure catalog and optionally render its Markdown."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def file_bytes(relative_path, expected_hash):
    path = (ROOT / relative_path).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"Файл вне репозитория: {relative_path}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError(f"Контрольная сумма изменилась: {relative_path}")
    return data


def diagram_names(value, diagram_type):
    if isinstance(value, dict):
        if value.get("_type") == diagram_type:
            yield value["name"]
        for child in value.values():
            yield from diagram_names(child, diagram_type)
    elif isinstance(value, list):
        for child in value:
            yield from diagram_names(child, diagram_type)


def validate(sections):
    ids, images = set(), set()
    for section in sections:
        model = json.loads(file_bytes(section["model"], section["model_sha256"]))
        names = set(diagram_names(model, section["diagram_type"]))
        for figure in section["figures"]:
            key, image = figure["id"], figure["image"]
            if key in ids or image in images:
                raise ValueError(f"Повтор рисунка или изображения: {key}")
            if not key.startswith(section["id"] + ".") or not figure["caption"].strip():
                raise ValueError(f"Неверный ID или пустая подпись: {key}")
            if figure["diagram"] not in names:
                raise ValueError(f"Нет диаграммы в модели: {figure['diagram']}")
            if not file_bytes(image, figure["image_sha256"]).startswith(PNG_SIGNATURE):
                raise ValueError(f"Файл не является PNG: {image}")
            ids.add(key)
            images.add(image)
    return len(ids)


def render(sections, output):
    blocks = []
    for section in sections:
        blocks.append(f"## {section['title']}")
        for figure in section["figures"]:
            path = Path(os.path.relpath(ROOT / figure["image"], output.parent)).as_posix()
            caption = figure["caption"]
            blocks.append(f"<!-- figure:{figure['id']} -->\n"
                          f"![{caption}]({quote(path, safe='/:')})\n\n"
                          f"{caption}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--section", help="ID одного раздела")
    parser.add_argument("--output", type=Path, help="Путь к выходному Markdown-файлу")
    args = parser.parse_args()
    try:
        catalog = json.loads((ROOT / "report/figures.json").read_text(encoding="utf-8"))
        if catalog["schema_version"] != 1:
            raise ValueError("Неподдерживаемая версия реестра")
        sections = catalog["sections"]
        ids = [section["id"] for section in sections]
        if len(set(ids)) != len(ids):
            raise ValueError("Повтор ID раздела")
        if args.section:
            sections = [section for section in sections if section["id"] == args.section]
            if not sections:
                raise ValueError(f"Неизвестный раздел: {args.section}")
        count = validate(sections)
        if args.output:
            render(sections, args.output.resolve())
        print(f"Проверено рисунков: {count}")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
