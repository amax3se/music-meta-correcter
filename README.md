<h1 align="center">That code was made with AI</h1>
<div align="center">All code was maid using AI. I was just too lazy to write everything myself :]</div>

# Music metadata correcter
Maybe you have an mp3 player. Maybe you want albums and tracks on it look prettier. If any of this resonates with you, my congratulations - you’ve found a repo that will help with this.

## Features

- Bulk editing of common audio tags:
  - artist
  - album artist
  - album
  - genre
  - year/date
  - title
  - track number
- Interactive artist entry mode.
- Rename files using tags such as `{artist}`, `{title}`, `{album}`, `{track}`.
- Recursive folder processing by default.
- Optional dry-run preview.
- Optional backup before modifying or renaming files.
- Natural sorting for files and folders.

## Supported formats

- `.mp3`
- `.flac`
- `.m4a`
- `.mp4`
- `.ogg`
- `.oga`
- `.opus`

MP3 files use ID3 tags, MP4/M4A files use iTunes-style atoms, and FLAC/OGG/Opus files use Vorbis-style comments.

## Requirements

- Python 3.8 or newer
- [mutagen](https://pypi.org/project/mutagen/)


## Basic usage

```bash
python tag_tool.py /path/to/music [options]
```

On Linux/macOS you may need to use:

```bash
python3 tag_tool.py /path/to/music [options]
```

At least one action must be specified, for example:

- `--artist`
- `--album`
- `--ask-artist`
- `--auto-track`
- `--title-from-filename`
- `--rename`


## Interactive artist mode
Use `--ask-artist` to manually enter or confirm the artist for each track:

```bash
python tag_tool.py /path/to/music --ask-artist
```

For each file, the script shows the current title, album, and artist, then asks for input.

### Interactive input keys

| Input | Action |
|---|---|
| `Enter` | Keep the current artist unchanged. |
| `s` | Skip the current file. |
| `*` | Reuse the previous non-empty answer for all remaining files. |
| `q` | Quit. Already saved files remain saved. |
| Any text | Set that text as the artist for the current file. |

Example:

```text
[1/12] Artist Name - Album Name/01 Song.mp3
  title: Song | album: Album Name | artist: (empty)
  Artist (Enter=keep, s=skip, *=same for all, q=quit):
```

If you want `Enter` to mean “keep current value”, avoid combining `--ask-artist` with `--artist`.

## Rename templates

Use `--rename` with a template string:

```bash
python tag_tool.py /path/to/music --rename "{artist} - {title}"
```

Available tokens:

| Token | Meaning |
|---|---|
| `{title}` | Track title |
| `{artist}` | Track artist |
| `{album}` | Album name |
| `{albumartist}` | Album artist |
| `{genre}` | Genre |
| `{date}` | Date/year tag |
| `{track}` | Track number from tags |
| `{n}` | File index inside the current folder, zero-padded to two digits |

Examples:

```bash
--rename "{artist} - {title}"
```

```bash
--rename "{track} - {title}"
```

```bash
--rename "{albumartist} - {album} - {track} - {title}"
```

If a tag used in the template is empty, the file will not be renamed.

For example, if the template contains `{artist}` but the file has no artist tag, renaming is skipped for that file.

## File name safety

Generated file names are automatically sanitized:

- Unsafe characters are replaced.
- Multiple spaces are collapsed.
- Leading/trailing dots and spaces are removed.
- Very long names are truncated.

If the target file name already exists, the script adds a suffix:

```text
Artist - Title.mp3
Artist - Title (2).mp3
Artist - Title (3).mp3
```

## Options

| Option | Description |
|---|---|
| `folder` | Folder to process. Required. |
| `--artist VALUE` | Set the artist tag. |
| `--albumartist VALUE` | Set the album artist tag. |
| `--album VALUE` | Set the album tag. |
| `--genre VALUE` | Set the genre tag. |
| `--year VALUE` | Set the year/date tag. |
| `--ask-artist` | Interactively ask for the artist for each file. |
| `--auto-track` | Automatically set track number based on file order inside each folder. |
| `--title-from-filename` | Set the title from the file name. Leading track numbers like `01 -` are removed. Underscores are replaced with spaces. |
| `--only-fill` | Only fill empty tags. Existing values are not overwritten. |
| `--rename TEMPLATE` | Rename files using the given template. |
| `--no-recursive` | Process only the given folder, without subfolders. |
| `--dry-run` | Preview changes without saving tags or renaming files. |
| `--backup FOLDER` | Copy original files into the backup folder before modifying or renaming them. |
| `--id3v24` | Save MP3 ID3 tags as version 2.4 instead of the default 2.3. |

# License
MIT
