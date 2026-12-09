# tag_tool.py — массовое редактирование тегов + интерактивный ввод исполнителя.
# Зависимость: pip install mutagen

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

try:
    import mutagen
    from mutagen.mp3 import MP3
    from mutagen.mp4 import MP4
    from mutagen.id3 import Encoding, TIT2, TPE1, TPE2, TALB, TCON, TDRC, TRCK
except ImportError:
    sys.exit("Нужен mutagen:  pip install mutagen")

SUPPORTED_EXT = {".mp3", ".flac", ".m4a", ".mp4", ".ogg", ".oga", ".opus"}

ID3_FRAMES = {
    "title": TIT2, "artist": TPE1, "albumartist": TPE2,
    "album": TALB, "genre": TCON, "date": TDRC, "tracknumber": TRCK,
}
MP4_ATOMS = {
    "title": "\xa9nam", "artist": "\xa9ART", "albumartist": "aART",
    "album": "\xa9alb", "genre": "\xa9gen", "date": "\xa9day",
    "tracknumber": "trkn",
}
TOKENS = {"title", "artist", "album", "albumartist", "genre", "date", "track", "n"}

SKIP = object()  #哨哨


class Quit(Exception):
    """Пользователь нажал q — аккуратно выходим."""


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def get_tag(audio, key):
    if isinstance(audio, MP3):
        if audio.tags is None:
            return ""
        ids = [ID3_FRAMES[key].__name__]
        if key == "date":
            ids.append("TYER")
        for fid in ids:
            frames = audio.tags.getall(fid)
            if frames:
                return str(frames[0]).strip()
        return ""
    if isinstance(audio, MP4):
        if audio.tags is None:
            return ""
        v = audio.tags.get(MP4_ATOMS[key])
        if not v:
            return ""
        if key == "tracknumber":
            n, total = v[0]
            return f"{n}/{total}" if total else str(n)
        return str(v[0]).strip()
    v = audio.get(key)
    return str(v[0]).strip() if v else ""


def set_tag(audio, key, value):
    value = str(value)
    if isinstance(audio, MP3):
        if audio.tags is None:
            audio.add_tags()
        cls = ID3_FRAMES[key]
        audio.tags.setall(cls.__name__, [cls(encoding=Encoding.UTF16, text=[value])])
    elif isinstance(audio, MP4):
        if audio.tags is None:
            audio.add_tags()
        if key == "tracknumber":
            parts = value.split("/")
            audio.tags[MP4_ATOMS[key]] = [(int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)]
        else:
            audio.tags[MP4_ATOMS[key]] = [value]
    else:
        audio[key] = value


def save_audio(audio, v24=False):
    if isinstance(audio, MP3):
        audio.save(v2_version=4 if v24 else 3, v1=1)
    else:
        audio.save()


def sanitize(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:120].rstrip(" .") or "untitled"


def title_from_filename(path):
    stem = re.sub(r"^\s*\d{1,3}\s*[-\u2013\u2014._]+\s*", "", path.stem)
    return stem.replace("_", " ").strip() or path.stem


def make_stem(template, audio, index):
    vals = {}
    for tok in set(re.findall(r"{(\w+)}", template)):
        if tok == "n":
            vals[tok] = f"{index:02d}"
        elif tok == "track":
            raw = get_tag(audio, "tracknumber").split("/")[0].strip()
            vals[tok] = raw.zfill(2) if raw.isdigit() else raw
        else:
            vals[tok] = get_tag(audio, tok)
    missing = [t for t, v in vals.items() if not v]
    if missing:
        return None, missing
    return sanitize(template.format(**vals)), None


def unique_target(src, stem):
    target = src.with_name(stem + src.suffix)
    if os.path.normcase(str(target)) == os.path.normcase(str(src)):
        return src
    n = 2
    while target.exists():
        target = src.with_name(f"{stem} ({n}){src.suffix}")
        n += 1
    return target


def do_backup(path, root, backup_dir, done):
    if not backup_dir or path in done:
        return
    dst = Path(backup_dir) / path.relative_to(root)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dst)
    done.add(path)


def iter_dirs(root, recursive):
    if recursive:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort(key=natkey)
            yield Path(dirpath), sorted(filenames, key=natkey)
    else:
        yield root, sorted((p.name for p in root.iterdir() if p.is_file()), key=natkey)


def ask_artist(rel, index, total, audio, state):
    """Спрашивает исполнителя. Возвращает строку, None (оставить) или SKIP."""
    if state["sticky"] is not None:
        print(f"\n[{index}/{total}] {rel}  ->  {state['sticky']}  (авто)")
        return state["sticky"]
    cur = get_tag(audio, "artist")
    title = get_tag(audio, "title") or "?"
    album = get_tag(audio, "album")
    print(f"\n[{index}/{total}] {rel}")
    print(f"  title: {title} | album: {album or '-'} | artist: {cur or '(пусто)'}")
    while True:
        try:
            ans = input("  Исполнитель (Enter=оставить, s=скип, *=как предыдущий для всех, q=выход): ").strip()
        except EOFError:
            raise Quit
        if ans.lower() == "q":
            raise Quit
        if ans.lower() == "s":
            return SKIP
        if ans == "*":
            if state["last"] is None:
                print("  Пока не было ни одного ответа — введи имя или Enter.")
                continue
            state["sticky"] = state["last"]
            return state["sticky"]
        if ans == "":
            return None
        state["last"] = ans
        return ans


def process_file(path, root, index, total, args, backup_done, stats, state):
    audio = mutagen.File(str(path))
    if audio is None:
        raise ValueError("формат не распознан или файл битый")
    rel = path.relative_to(root)

    requested = {}
    if args.title_from_filename:
        requested["title"] = title_from_filename(path)
    for key, val in (("artist", args.artist), ("albumartist", args.albumartist),
                     ("album", args.album), ("genre", args.genre), ("date", args.year)):
        if val is not None:
            requested[key] = val
    if args.auto_track:
        requested["tracknumber"] = str(index)

    # интерактивный ввод исполнителя (перекрывает --artist, если введён)
    if args.ask_artist and not (args.only_fill and get_tag(audio, "artist")):
        ans = ask_artist(rel, index, total, audio, state)
        if ans is SKIP:
            print(f"  [скип] {rel}")
            return
        if ans is not None:
            requested["artist"] = ans

    changes = []
    for key, new in requested.items():
        old = get_tag(audio, key)
        if args.only_fill and old:
            continue
        if old == new:
            continue
        set_tag(audio, key, new)
        changes.append((key, old, new))

    if changes:
        if not args.ask_artist:
            print(f"\n{rel}")
        for key, old, new in changes:
            print(f"  {key}: '{old}' -> '{new}'")
        if not args.dry_run:
            do_backup(path, root, args.backup, backup_done)
            save_audio(audio, v24=args.id3v24)
        stats["modified"] += 1

    if args.rename:
        stem, missing = make_stem(args.rename, audio, index)
        if stem is None:
            print(f"  [пропуск переименования] {rel}: пустые поля: {', '.join(missing)}")
            return
        target = unique_target(path, stem)
        if target != path:
            print(f"  rename: {path.name} -> {target.name}")
            if not args.dry_run:
                do_backup(path, root, args.backup, backup_done)
                path.rename(target)
            stats["renamed"] += 1


def main():
    p = argparse.ArgumentParser(
        description="Массовое редактирование тегов и переименование музыки (MP3/FLAC/M4A/OGG).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=r"""Примеры:
  python music-correcter.py "E:\MUSIC" --ask-artist --rename "{artist} - {title}"
  python music-correcter.py "E:\MUSIC\Album" --ask-artist --album "Название" --auto-track --rename "{track} - {title}"
  python music-correcter.py "E:\MUSIC" --artist "Кино" --album "Группа крови" --dry-run

Токены шаблона: {title} {artist} {album} {albumartist} {genre} {date} {track} {n}""",
    )
    p.add_argument("folder")
    p.add_argument("--artist")
    p.add_argument("--albumartist")
    p.add_argument("--album")
    p.add_argument("--genre")
    p.add_argument("--year")
    p.add_argument("--ask-artist", action="store_true", help="спрашивать исполнителя для каждого файла")
    p.add_argument("--auto-track", action="store_true")
    p.add_argument("--title-from-filename", action="store_true")
    p.add_argument("--only-fill", action="store_true")
    p.add_argument("--rename", metavar="ШАБЛОН")
    p.add_argument("--no-recursive", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--backup", metavar="ПАПКА")
    p.add_argument("--id3v24", action="store_true")
    args = p.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        p.error(f"папка не найдена: {root}")
    if args.rename:
        unknown = set(re.findall(r"{(\w+)}", args.rename)) - TOKENS
        if unknown:
            p.error(f"неизвестные токены в шаблоне: {unknown}")
    if not any([args.artist, args.albumartist, args.album, args.genre, args.year,
                args.auto_track, args.title_from_filename, args.rename, args.ask_artist]):
        p.error("нечего делать: укажи хотя бы один параметр (--artist, --ask-artist, --rename, ...)")

    if args.ask_artist:
        print("Интерактивный режим: Enter — оставить как есть, s — пропустить файл,")
        print("  * — повторить предыдущий ответ для всех оставшихся файлов, q — выйти.")

    stats = {"total": 0, "modified": 0, "renamed": 0, "errors": 0}
    backup_done = set()
    state = {"last": None, "sticky": None}
    try:
        for folder, names in iter_dirs(root, recursive=not args.no_recursive):
            files = [folder / n for n in names if Path(n).suffix.lower() in SUPPORTED_EXT]
            for i, path in enumerate(files, 1):
                stats["total"] += 1
                try:
                    process_file(path, root, i, len(files), args, backup_done, stats, state)
                except Quit:
                    raise
                except Exception as e:
                    stats["errors"] += 1
                    print(f"[ошибка] {path}: {e}")
    except Quit:
        print("\nОстановлено по q.")
    except KeyboardInterrupt:
        print("\nПрервано (Ctrl+C). Сохранённые файлы остались сохранёнными.")

    print(f"\nИтог: файлов {stats['total']}, с изменёнными тегами {stats['modified']}, "
          f"переименовано {stats['renamed']}, ошибок {stats['errors']}"
          + ("  [dry-run: ничего не записано]" if args.dry_run else ""))


if __name__ == "__main__":
    main()
