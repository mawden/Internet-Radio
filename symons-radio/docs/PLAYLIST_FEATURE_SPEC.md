# Playlist Generation Feature Specification

## Overview

Add playlist creation functionality to the Mood Map module, allowing users to generate playlists based on audio feature similarity using the Voyager 6D nearest-neighbor index.

---

## Playlist Generation Methods

### 1. Manual Selection from Library
- **UI**: Multi-select in Songs treeview (Ctrl+click, Shift+click)
- **Action**: "Add to Playlist" button or right-click context menu
- **Output**: Selected tracks added to playlist in selection order

### 2. Seed-Based Generation (Mood Map)
- **UI**: Right-click on any point in polar plot or 6D plot
- **Context Menu Options**:
  - "Create playlist from here (10 tracks)"
  - "Create playlist from here (20 tracks)"
  - "Create playlist from here (custom...)" → dialog for count
- **Algorithm**:
  1. Start with selected seed track
  2. Query Voyager index for nearest neighbor
  3. Add neighbor to playlist, use it as new seed
  4. Repeat until desired count reached
  5. Avoid duplicates (track visited set)

### 3. Feature Range Selection
- **UI**: Sliders or brush selection on 6D plot axes
- **Filter Criteria**:
  - BPM range (e.g., 90-120)
  - Energy level (Low/Medium/High)
  - Custom feature thresholds
- **Output**: All tracks matching criteria added to playlist

### 4. Cluster-Based Playlists
- **UI**: "Generate Mood Clusters" button
- **Algorithm**: K-means clustering on 6D feature space
- **Output**: Multiple playlists, one per cluster (e.g., "Energetic", "Chill", "Dark")

### 5. Journey/Gradient Playlist
- **UI**: Select start track and end track on map
- **Algorithm**: Find path through feature space from A to B
- **Use Case**: Smooth transition from high-energy to chill, or vice versa

---

## Playlist Management UI

### Playlist Panel (New Tab or Sidebar)
```
+------------------------------------------+
| Playlists                    [+] [Import] |
+------------------------------------------+
| > My Chill Mix (15 tracks)               |
| > Workout Energy (22 tracks)             |
| > Late Night Vibes (18 tracks)           |
+------------------------------------------+
| [Play] [Shuffle] [Export] [Delete]       |
+------------------------------------------+
```

### Playlist Editor
- Drag-and-drop reordering
- Remove individual tracks
- Add tracks from library search
- Rename playlist
- View playlist statistics (avg BPM, total duration, energy spread)

---

## Export Formats

### 1. M3U/M3U8 (Standard)
```
#EXTM3U
#EXTINF:245,Artist - Track Name
/path/to/file.mp3
```

### 2. PLS Format
```
[playlist]
File1=/path/to/file.mp3
Title1=Artist - Track Name
Length1=245
NumberOfEntries=10
```

### 3. JSON (For Backup/Import)
```json
{
  "name": "My Playlist",
  "created": "2026-02-05",
  "tracks": [
    {"path": "/path/to/file.mp3", "voyager_id": 42, "bpm": 120}
  ]
}
```

### 4. Copy to Folder
- Export playlist tracks to a new folder
- Option to rename files with sequence numbers (01_Track.mp3, 02_Track.mp3)

---

## Implementation Plan

### Phase 1: Core Infrastructure
1. Create `PlaylistManager` class in `core/playlist_manager.py`
   - Playlist CRUD operations
   - Persistence (JSON file storage)
   - Export functions (M3U, PLS, JSON)

2. Add `get_nearest_chain(seed_id, count)` to `MoodMapBackend`
   - Returns ordered list of track IDs following nearest-neighbor chain
   - Tracks visited set to avoid loops

### Phase 2: UI Integration
1. Add playlist panel to Mood Map tab (collapsible sidebar or sub-tab)
2. Right-click context menu on polar plot points
3. Multi-select support in Songs treeview
4. "Create Playlist" dialog with options

### Phase 3: Advanced Features
1. Feature range filtering UI
2. Cluster generation (requires sklearn)
3. Journey/gradient playlist algorithm
4. Playlist statistics display

---

## Data Storage

### Location
```
~/.config/symons-radio/playlists/
  ├── playlists.json      # Index of all playlists
  ├── my_chill_mix.json   # Individual playlist data
  └── workout_energy.json
```

### Playlist Index Schema
```json
{
  "playlists": [
    {
      "id": "uuid-here",
      "name": "My Chill Mix",
      "created": "2026-02-05T12:00:00",
      "modified": "2026-02-05T14:30:00",
      "track_count": 15,
      "total_duration": 3600,
      "generation_method": "seed_nearest",
      "seed_track_id": 42
    }
  ]
}
```

---

## UI Mockup: Seed Playlist Dialog

```
+---------------------------------------------+
| Create Playlist from Seed                   |
+---------------------------------------------+
| Seed Track: "Hells Bells" - AC/DC           |
| BPM: 114 | Energy: High                     |
+---------------------------------------------+
| Number of tracks: [20    ] [slider 5-50]    |
|                                             |
| [ ] Include seed track in playlist          |
| [x] Avoid duplicate artists                 |
| [ ] Limit BPM variance to +/- [15] BPM      |
+---------------------------------------------+
| Preview:                                    |
| 1. Hells Bells - AC/DC (114 BPM)           |
| 2. Back in Black - AC/DC (96 BPM)          |
| 3. Highway to Hell - AC/DC (116 BPM)       |
| ...                                         |
+---------------------------------------------+
|              [Cancel]  [Create Playlist]    |
+---------------------------------------------+
```

---

## API Methods

### MoodMapBackend Additions
```python
def get_nearest_chain(self, seed_id: int, count: int,
                      exclude_ids: set = None) -> List[int]:
    """Get chain of nearest neighbors starting from seed"""

def get_tracks_in_range(self, feature: str, min_val: float,
                        max_val: float) -> List[int]:
    """Get all track IDs with feature value in range"""

def get_tracks_by_cluster(self, n_clusters: int = 5) -> Dict[int, List[int]]:
    """Cluster tracks and return {cluster_id: [track_ids]}"""
```

### PlaylistManager
```python
class PlaylistManager:
    def create_playlist(self, name: str, track_ids: List[int]) -> str
    def delete_playlist(self, playlist_id: str) -> bool
    def add_tracks(self, playlist_id: str, track_ids: List[int]) -> bool
    def remove_track(self, playlist_id: str, track_id: int) -> bool
    def reorder_tracks(self, playlist_id: str, new_order: List[int]) -> bool
    def export_m3u(self, playlist_id: str, output_path: str) -> bool
    def export_pls(self, playlist_id: str, output_path: str) -> bool
    def export_folder(self, playlist_id: str, output_dir: str,
                      numbered: bool = True) -> bool
    def get_all_playlists(self) -> List[dict]
    def get_playlist(self, playlist_id: str) -> dict
```

---

## Dependencies

- **Required**: None (uses existing Voyager index)
- **Optional**:
  - `scikit-learn` for K-means clustering
  - `mutagen` for M3U duration metadata (already installed)

---

## Priority Order

1. **High**: Seed-based generation (core use case for Mood Map)
2. **High**: M3U export (standard format, works with most players)
3. **Medium**: Manual selection from library
4. **Medium**: Playlist management UI
5. **Low**: Feature range filtering
6. **Low**: Cluster-based playlists
7. **Low**: Journey/gradient playlists

---

## Notes

- Playlists should reference tracks by file path (portable) with Voyager ID as backup
- Handle missing files gracefully (mark as unavailable, don't crash)
- Consider "smart playlist" concept - auto-updating based on criteria
- VLC integration: Could send playlist directly to VLC via command line or D-Bus
