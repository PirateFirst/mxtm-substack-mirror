# MXTM Substack Mirror

A public Markdown mirror of [MXTM's Newsletter](https://mxtm.substack.com) by Pirate First By Nature (Martin Chartrand), built in public so the canon stays readable, searchable and linkable even if any single platform changes.

Every public post is saved as a clean Markdown file with its full-resolution original cover image. Audio and video files are not stored here. Instead, each post links to its lightweight YouTube copy on the [@veejaytsunamix](https://www.youtube.com/@veejaytsunamix) channel, with the Substack audio kept as a backup link.

## Where things are

- [substack/INDEX.md](substack/INDEX.md): chronological catalog of every mirrored post.
- [substack/AUDIO-INDEX.md](substack/AUDIO-INDEX.md): posts with audio or songs, showing the YouTube audio/video link first and the Substack audio URL as backup.
- [substack/posts/](substack/posts/): one Markdown file per post.
- [substack/images/](substack/images/): full-resolution original cover images, named after the post slug. Identical covers are stored once and shared.
- [youtube/INDEX.md](youtube/INDEX.md): the full public channel index (videos and shorts) with compact thumbnails in [youtube/images/](youtube/images/).
- [youtube/feed.xml](youtube/feed.xml): a persistent cloned Atom feed of the channel. YouTube's own RSS feed only lists the latest 15 uploads; this clone keeps every video ever indexed.
- [youtube/videos.json](youtube/videos.json): the same channel index as structured data.
- [scripts/sync_mirror.py](scripts/sync_mirror.py): the sync script, written with the Python 3 standard library only.

## How the YouTube audio cross-links work

The sync script compares each Substack post title (and slug) with every YouTube title after normalizing accents, emoji, punctuation and letter case, across all languages of the canon. A match is accepted when a YouTube description links the post, when the normalized titles are identical, or when they are clearly similar and the distinctive words agree. When a post carries Substack audio, a matching duration is used as extra confirmation. Each post file shows the result near the top:

- Date, canonical Substack URL, word count and cover image.
- Matched YouTube audio/video, with the video title and link.
- Substack audio backup, with its duration when known.

Automatic matching is conservative, so some posts have no YouTube match even when a related video exists.

## Updates

The GitHub Actions workflow [mirror-sync.yml](.github/workflows/mirror-sync.yml) runs twice a month, at 8:00 PM Eastern on the 1st and the 15th, and can also be started by hand. It adds new public posts with their original cover images, merges new uploads from the public YouTube RSS feed into the persistent index and cloned feed, re-runs the cross-linker and refreshes the indexes. It needs no secrets and commits only when something changed.

To run it locally:

    python3 scripts/sync_mirror.py

## Links

- Newsletter: [mxtm.substack.com](https://mxtm.substack.com)
- Purveyor: [purveyor.site](https://purveyor.site)
- YouTube: [@veejaytsunamix](https://www.youtube.com/@veejaytsunamix)

#TheEndOfTheWorldIsCancelled
