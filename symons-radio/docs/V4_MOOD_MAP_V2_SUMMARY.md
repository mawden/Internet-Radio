# Mood Map v2 - Voyager Nearest-Neighbor Integration

## Overview

Mood Map v2 upgrades the music visualization tab from a browse-and-analyze-per-session workflow to a persistent Voyager-indexed library with nearest-neighbor search, auto-next playback, and vector line visualization. All existing features (presets, matplotlib polar plot, pulse effect, progress ring) are preserved.

## What Changed

### Files Modified

| File | Change |
|------|--------|
| `src/core/constants.py` | Added 4 path/dimension constants for Voyager persistence |
| `src/ui/mood_map_ui.py` | Major rewrite - backend integration, Process button, Auto Next, vector lines |
| `src/radio_app.py` | Added `get_player_state` callback for VLC state polling |

### Files Created

| File | Purpose |
|------|---------|
| `src/core/mood_map_backend.py` | Voyager HNSW index + JSON metadata backend engine |

### Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `voyager` | 2.1.0 | HNSW approximate nearest-neighbor search |
| `librosa` | (existing) | Audio feature extraction |
| `numpy` | (existing) | Numerical operations |
| `matplotlib` | (existing) | Polar plot visualization |
| `mutagen` | (existing) | ID3 tag reading |

All new dependencies are handled gracefully via try/except with availability flags.

## Architecture

### Backend: `MoodMapBackend` (src/core/mood_map_backend.py)

Manages a Voyager HNSW index paired with JSON metadata for persistent 6-dimensional feature storage.

**6D Feature Vector:**
| Dimension | Feature | Extraction | Normalization Range |
|-----------|---------|-----------|-------------------|
| 0 | BPM | librosa beat tracking | 40 - 220 |
| 1 | Brightness | Spectral centroid / 5000 | 0.0 - 2.0 |
| 2 | Noisiness | Spectral flatness * 10 | 0.0 - 1.0 |
| 3 | Loudness | RMS energy * 100 | 0.0 - 10.0 |
| 4 | Percussion | Zero-crossing rate * 50 | 0.0 - 5.0 |
| 5 | Crispness | Spectral rolloff / 10000 | 0.0 - 2.0 |

**Key Methods:**
- `sync_library(scan_dirs)` - Recursively scans directories for .mp3 files, identifies new and deleted files, rebuilds index on deletions
- `batch_process(file_paths, progress_callback)` - Analyzes new files with progress reporting
- `analyze_and_add(file_path)` - Extracts features (20s librosa sample), normalizes to 0-1 vector, adds to Voyager index
- `get_next_nearest(current_id)` - Voyager k=2 query, returns the nearest neighbor excluding self
- `get_nearest_info(current_id)` - Returns (next_id, distance) tuple
- `save_all()` / `load_metadata()` / `load_or_create_index()` - Persistence operations

### Persistence Files

| File | Format | Content |
|------|--------|---------|
| `data/mood_map_6d.vt` | Binary (Voyager) | HNSW index with 6D vectors |
| `data/song_metadata.json` | JSON | `{voyager_id: {path, name, track, artist, duration, features, vector}}` |

### UI Changes (src/ui/mood_map_ui.py)

**Removed:**
- Folder label, Browse button, `folder_path` StringVar
- `_browse_folder()`, `_analyze_and_display()`, `_extract_features()` methods

**Added:**
- **Process button** - Scans `data/Recordings/Split/` and `data/Library/` directories
- **Auto Next checkbox** - Enables automatic playback of nearest neighbor when track ends
- **Vector line** - Dashed line drawn on polar plot from current song to its nearest neighbor
- **VLC state polling** - 1-second after() loop checks if VLC has ended (state == 6)
- **Persistent song list** - Songs load from JSON on startup, no re-analysis needed

### Callback Addition (src/radio_app.py)

Added `_mood_map_get_player_state()` which returns `self.player.get_state()` for auto-next end-of-track detection.

## Data Flow

```
Startup
  MoodMapBackend.__init__()
    -> load_metadata() from song_metadata.json
    -> load_or_create_index() from mood_map_6d.vt
    -> _populate_song_list() into Treeview

[Process Button]
  sync_library([Split/, Library/])
    -> Walk directories, find .mp3 files
    -> Identify new files (not in index)
    -> Remove deleted files, rebuild index if needed
  batch_process(new_files)
    -> extract_features() for each (20s librosa sample)
    -> normalize() to 6D vector
    -> add to Voyager index + song_data dict
  save_all()
    -> Write mood_map_6d.vt + song_metadata.json
  _populate_song_list()
    -> Refresh Treeview

[Click Song/Dot]
  _play_song_at_index()
    -> Set _current_voyager_id
    -> on_play_file(path) -> VLC plays
    -> _draw_neighbor_line() -> dashed line to nearest
    -> _start_check_loop() if Auto Next checked

[Auto-Next Loop] (every 1s)
  _check_vlc_state()
    -> get_player_state() -> VLC state
    -> If state == Ended and Auto Next checked:
       -> get_next_nearest(current_id)
       -> _play_by_voyager_id(next_id)
       -> Cycle continues
```

## Constants Added

```python
# In src/core/constants.py
MOOD_MAP_DATA_DIR = os.path.join(_APP_DIR, 'data')
MOOD_MAP_INDEX_FILE = os.path.join(_APP_DIR, 'data', 'mood_map_6d.vt')
MOOD_MAP_DATA_FILE = os.path.join(_APP_DIR, 'data', 'song_metadata.json')
MOOD_MAP_DIMENSIONS = 6
```

## Scan Directories

The Process button scans these directories recursively for .mp3 files:

1. `data/Recordings/Split/` - Split recordings from the Track Splitter tab
2. `data/Library/` - User's music library

## Verification Checklist

See `docs/mood_map_v2_verification.txt` for the full test procedure.

Quick smoke test:
1. Start app, go to Mood Map tab - song list loads from persistence (or empty on first run)
2. Click **Process** - scans directories, analyzes new files, shows progress
3. Select preset, click **Generate Map** - polar plot renders
4. Click a dot - song plays, pulse animates, dashed line to nearest neighbor
5. Check **Auto Next** - when track ends, nearest neighbor auto-plays
6. Close and reopen - song list persists without re-analysis
7. Verify `data/mood_map_6d.vt` and `data/song_metadata.json` exist
