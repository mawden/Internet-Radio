"""
Symon's Internet Radio Player v4.0.0 - Mood Map Backend
Voyager HNSW index + JSON metadata for persistent 6D feature storage
"""

import os
import json
import logging

# Optional imports
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

try:
    from voyager import Index, Space
    VOYAGER_AVAILABLE = True
except ImportError:
    VOYAGER_AVAILABLE = False

from core.constants import (
    MOOD_MAP_DATA_DIR,
    MOOD_MAP_INDEX_FILE,
    MOOD_MAP_DATA_FILE,
    MOOD_MAP_DIMENSIONS,
)

logger = logging.getLogger(__name__)

# Normalization constants (matching existing _extract_features scaling)
# Order: BPM, Brightness, Noisiness, Loudness, Percussion, Crispness
NORM_MINS = [40.0, 0.0, 0.0, 0.0, 0.0, 0.0]
NORM_MAXS = [220.0, 2.0, 1.0, 10.0, 5.0, 2.0]

FEATURE_KEYS = ['bpm', 'brightness', 'noisiness', 'loudness', 'percussion', 'crispness']


class MoodMapBackend:
    """Manages Voyager HNSW index + JSON metadata for persistent 6D feature storage"""

    def __init__(self):
        self.song_data = {}  # {voyager_id: {path, name, track, artist, duration, features, vector}}
        self.index = None
        self._next_id = 0
        self._path_to_id = {}  # reverse lookup: file_path -> voyager_id

        self._needs_reindex = False

        os.makedirs(MOOD_MAP_DATA_DIR, exist_ok=True)
        self.load_metadata()
        self.load_or_create_index()

        # Save cleaned data if duplicates were removed
        if self._needs_reindex:
            self.save_all()

    def load_metadata(self):
        """Read JSON metadata, convert string keys to int, deduplicate by path"""
        if os.path.exists(MOOD_MAP_DATA_FILE):
            try:
                with open(MOOD_MAP_DATA_FILE, 'r') as f:
                    raw = json.load(f)
                loaded = {int(k): v for k, v in raw.items()}

                # Deduplicate: keep only the first entry per file path
                seen_paths = {}
                self.song_data = {}
                for vid in sorted(loaded.keys()):
                    path = loaded[vid].get('path', '')
                    if path not in seen_paths:
                        seen_paths[path] = vid
                        self.song_data[vid] = loaded[vid]

                dupes = len(loaded) - len(self.song_data)
                if dupes > 0:
                    logger.info(f"MoodMapBackend: Removed {dupes} duplicate entries")
                    self._needs_reindex = True

                if self.song_data:
                    self._next_id = max(self.song_data.keys()) + 1
                self._path_to_id = {v['path']: k for k, v in self.song_data.items()}
                logger.info(f"MoodMapBackend: Loaded {len(self.song_data)} songs from metadata")
            except Exception as e:
                logger.error(f"MoodMapBackend: Error loading metadata: {e}")
                self.song_data = {}
                self._next_id = 0
                self._path_to_id = {}
        else:
            self.song_data = {}
            self._next_id = 0
            self._path_to_id = {}

    def load_or_create_index(self):
        """Load .vt file or create new Voyager index"""
        if not VOYAGER_AVAILABLE:
            self.index = None
            return

        if self._needs_reindex and self.song_data:
            # Duplicates were removed - rebuild index from clean song_data
            self._rebuild_index()
            logger.info(f"MoodMapBackend: Rebuilt index after dedup ({len(self.index)} vectors)")
        elif os.path.exists(MOOD_MAP_INDEX_FILE) and self.song_data:
            try:
                self.index = Index.load(MOOD_MAP_INDEX_FILE)
                logger.info(f"MoodMapBackend: Loaded Voyager index with {len(self.index)} vectors")
            except Exception as e:
                logger.error(f"MoodMapBackend: Error loading index, creating new: {e}")
                self._create_new_index()
        else:
            self._create_new_index()

    def _create_new_index(self):
        """Create a fresh Voyager index"""
        if VOYAGER_AVAILABLE:
            self.index = Index(Space.Euclidean, num_dimensions=MOOD_MAP_DIMENSIONS)
            logger.info("MoodMapBackend: Created new Voyager index")

    @staticmethod
    def normalize(feature_dict):
        """Fixed min-max scaling to 0-1 using predefined ranges"""
        vector = []
        for i, key in enumerate(FEATURE_KEYS):
            val = feature_dict.get(key, 0.0)
            lo, hi = NORM_MINS[i], NORM_MAXS[i]
            if hi > lo:
                normed = (val - lo) / (hi - lo)
                normed = max(0.0, min(1.0, normed))
            else:
                normed = 0.5
            vector.append(normed)
        return vector

    def extract_features(self, file_path):
        """Extract audio features from file using librosa + mutagen"""
        if not LIBROSA_AVAILABLE or not NUMPY_AVAILABLE:
            return None

        try:
            y, sr = librosa.load(file_path, duration=20)

            # BPM
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            bpm = float(tempo)

            # Duration
            dur = librosa.get_duration(path=file_path)

            # Loudness (RMS energy)
            rms = np.mean(librosa.feature.rms(y=y))
            loudness = float(rms) * 100

            # Noisiness (Spectral flatness)
            flatness = np.mean(librosa.feature.spectral_flatness(y=y))
            noisiness = float(flatness) * 10

            # Brightness (Spectral centroid)
            centroid = np.mean(librosa.feature.spectral_centroid(y=y, sr=sr))
            brightness = float(centroid) / 5000

            # Percussion (Zero crossing rate)
            zcr = np.mean(librosa.feature.zero_crossing_rate(y=y))
            percussion = float(zcr) * 50

            # Crispness (Spectral rolloff)
            rolloff = np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr))
            crispness = float(rolloff) / 10000

            # Get ID3 tags
            artist = ''
            track = ''
            try:
                from mutagen.mp3 import MP3
                audio = MP3(file_path)
                if audio.tags:
                    artist = str(audio.tags.get('TPE1', [''])[0])
                    track = str(audio.tags.get('TIT2', [''])[0])
            except Exception:
                pass

            if not track:
                track = os.path.splitext(os.path.basename(file_path))[0]

            return {
                'bpm': bpm,
                'loudness': loudness,
                'noisiness': noisiness,
                'brightness': brightness,
                'percussion': percussion,
                'crispness': crispness,
                'duration': dur,
                'artist': artist,
                'track': track,
            }
        except Exception as e:
            logger.warning(f"MoodMapBackend: Error analyzing {file_path}: {e}")
            return None

    def analyze_and_add(self, file_path):
        """Extract features, normalize, add to Voyager index, store metadata"""
        # Skip if already indexed
        if file_path in self._path_to_id:
            return self._path_to_id[file_path]

        features = self.extract_features(file_path)
        if features is None:
            return None

        vector = self.normalize(features)
        vid = self._next_id
        self._next_id += 1

        # Add to Voyager index
        if self.index is not None and NUMPY_AVAILABLE:
            self.index.add_item(np.array(vector, dtype=np.float32), id=vid)

        # Store metadata
        self.song_data[vid] = {
            'path': file_path,
            'name': os.path.basename(file_path),
            'track': features['track'],
            'artist': features['artist'],
            'duration': features['duration'],
            'features': {
                'bpm': features['bpm'],
                'loudness': features['loudness'],
                'noisiness': features['noisiness'],
                'brightness': features['brightness'],
                'percussion': features['percussion'],
                'crispness': features['crispness'],
            },
            'vector': vector,
        }
        self._path_to_id[file_path] = vid
        return vid

    def get_next_nearest(self, current_id):
        """Voyager query k=2, return the second result (nearest neighbor excluding self)"""
        if self.index is None or current_id not in self.song_data:
            return None
        if len(self.index) < 2:
            return None

        try:
            song = self.song_data[current_id]
            vector = np.array(song['vector'], dtype=np.float32)
            neighbors, distances = self.index.query(vector, k=min(2, len(self.index)))
            for nid in neighbors:
                if nid != current_id:
                    return int(nid)
            return None
        except Exception as e:
            logger.warning(f"MoodMapBackend: Nearest neighbor query failed: {e}")
            return None

    def get_nearest_info(self, current_id):
        """Return (next_id, distance) tuple for nearest neighbor"""
        if self.index is None or current_id not in self.song_data:
            return None, None
        if len(self.index) < 2:
            return None, None

        try:
            song = self.song_data[current_id]
            vector = np.array(song['vector'], dtype=np.float32)
            neighbors, distances = self.index.query(vector, k=min(2, len(self.index)))
            for i, nid in enumerate(neighbors):
                if nid != current_id:
                    return int(nid), float(distances[i])
            return None, None
        except Exception as e:
            logger.warning(f"MoodMapBackend: Nearest info query failed: {e}")
            return None, None

    def sync_library(self, scan_dirs):
        """Recursively find .mp3 files, identify new/deleted. Returns (new_file_paths, deleted_count)"""
        found_files = set()
        for scan_dir in scan_dirs:
            if not os.path.isdir(scan_dir):
                continue
            for root, _, files in os.walk(scan_dir):
                for f in files:
                    if f.lower().endswith('.mp3'):
                        found_files.add(os.path.join(root, f))

        # Find new files (not yet in index)
        new_files = [f for f in found_files if f not in self._path_to_id]

        # Find deleted files (in index but no longer on disk)
        deleted_count = 0
        ids_to_remove = []
        for vid, meta in list(self.song_data.items()):
            if meta['path'] not in found_files:
                ids_to_remove.append(vid)

        for vid in ids_to_remove:
            path = self.song_data[vid]['path']
            del self.song_data[vid]
            if path in self._path_to_id:
                del self._path_to_id[path]
            deleted_count += 1

        # If deletions occurred, rebuild the index
        if deleted_count > 0 and self.index is not None and NUMPY_AVAILABLE:
            self._rebuild_index()

        logger.info(f"MoodMapBackend: Sync found {len(new_files)} new, {deleted_count} deleted")
        return new_files, deleted_count

    def _rebuild_index(self):
        """Rebuild Voyager index from current song_data"""
        if not VOYAGER_AVAILABLE or not NUMPY_AVAILABLE:
            return
        self._create_new_index()
        for vid, meta in self.song_data.items():
            vector = np.array(meta['vector'], dtype=np.float32)
            self.index.add_item(vector, id=vid)

    def batch_process(self, file_paths, progress_callback=None):
        """Analyze new files with progress reporting"""
        total = len(file_paths)
        processed = 0
        for fp in file_paths:
            self.analyze_and_add(fp)
            processed += 1
            if progress_callback:
                progress_callback(processed, total)

    def save_all(self):
        """Save both .vt index and JSON metadata"""
        try:
            # Save metadata
            with open(MOOD_MAP_DATA_FILE, 'w') as f:
                json.dump({str(k): v for k, v in self.song_data.items()}, f, indent=2)

            # Save Voyager index
            if self.index is not None and len(self.index) > 0:
                self.index.save(MOOD_MAP_INDEX_FILE)

            logger.info(f"MoodMapBackend: Saved {len(self.song_data)} songs")
        except Exception as e:
            logger.error(f"MoodMapBackend: Error saving: {e}")

    def get_all_songs(self):
        """Return sorted list of (id, metadata) for treeview"""
        return sorted(self.song_data.items(), key=lambda x: x[1].get('track', '').lower())

    def update_file_path(self, old_path: str, new_path: str) -> bool:
        """
        Update stored file path after a rename on disk.

        Args:
            old_path: Previous absolute file path
            new_path: New absolute file path

        Returns:
            True if found and updated, False if not in index
        """
        vid = self._path_to_id.get(old_path)
        if vid is None:
            return False

        self.song_data[vid]['path'] = new_path
        self.song_data[vid]['name'] = os.path.basename(new_path)

        del self._path_to_id[old_path]
        self._path_to_id[new_path] = vid

        self.save_all()
        logger.info(f"MoodMapBackend: Updated path for vid {vid}: "
                     f"{os.path.basename(old_path)} -> {os.path.basename(new_path)}")
        return True
