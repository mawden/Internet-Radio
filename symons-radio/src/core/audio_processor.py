"""
Symon's Internet Radio Player v4.0.0 - Audio Processor
Audio manipulation utilities: ID3 tags, FFmpeg splitting, file operations
"""

import os
import subprocess
from typing import Optional, Tuple, Dict, Any


class AudioProcessor:
    """
    Handles audio file manipulation operations.
    Manages ID3 tagging, FFmpeg splitting, and file processing.
    """
    
    def __init__(self, logger=None):
        """
        Initialize audio processor.
        
        Args:
            logger: Optional logging function
        """
        self.logger = logger
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def add_id3_tags(self,
                     mp3_file: str,
                     artist: str = "",
                     title: str = "",
                     album: str = "",
                     station: str = "",
                     genre: str = "") -> bool:
        """
        Add ID3 tags to MP3 file.

        Args:
            mp3_file: Path to MP3 file
            artist: Artist name
            title: Track title
            album: Album name
            station: Radio station name
            genre: Genre name

        Returns:
            True if tags added successfully
        """
        try:
            from mutagen.id3 import ID3, TIT2, TPE1, TALB, TRSN, TPE2, TCON

            # Create or load ID3 tags
            try:
                tags = ID3(mp3_file)
            except:
                tags = ID3()

            # Add title
            if title:
                tags["TIT2"] = TIT2(encoding=3, text=title)

            # Add artist
            if artist:
                tags["TPE1"] = TPE1(encoding=3, text=artist)

            # Add album
            if album:
                tags["TALB"] = TALB(encoding=3, text=album)

            # Add station name
            if station:
                # TRSN = Internet radio station name (official tag)
                tags["TRSN"] = TRSN(encoding=3, text=station)
                # Also add as TPE2 (Band/Orchestra) for better compatibility
                tags["TPE2"] = TPE2(encoding=3, text=station)

            # Add genre
            if genre:
                tags["TCON"] = TCON(encoding=3, text=genre)

            # Save tags
            tags.save(mp3_file)
            
            self._log(f"ID3 tags added: {os.path.basename(mp3_file)}", "INFO")
            return True
            
        except ImportError:
            self._log("mutagen not installed - ID3 tagging skipped", "WARNING")
            return False
        except Exception as e:
            self._log(f"Error adding ID3 tags: {e}", "ERROR")
            return False
    
    def read_id3_tags(self, mp3_file: str) -> Dict[str, str]:
        """
        Read ID3 tags from MP3 file.
        
        Args:
            mp3_file: Path to MP3 file
            
        Returns:
            Dictionary with tag values
        """
        tags_dict = {
            'title': '',
            'artist': '',
            'album': '',
            'station': '',
            'genre': ''
        }
        
        try:
            from mutagen.id3 import ID3
            
            audio_tags = ID3(mp3_file)
            
            if 'TIT2' in audio_tags:  # Title
                tags_dict['title'] = str(audio_tags['TIT2'])
            if 'TPE1' in audio_tags:  # Artist
                tags_dict['artist'] = str(audio_tags['TPE1'])
            if 'TALB' in audio_tags:  # Album
                tags_dict['album'] = str(audio_tags['TALB'])
            if 'TRSN' in audio_tags:  # Internet radio station
                tags_dict['station'] = str(audio_tags['TRSN'])
            elif 'TPE2' in audio_tags:  # Band/Orchestra
                tags_dict['station'] = str(audio_tags['TPE2'])
            if 'TCON' in audio_tags:  # Genre
                tags_dict['genre'] = str(audio_tags['TCON'])
            
        except Exception as e:
            self._log(f"Error reading ID3 tags: {e}", "DEBUG")
        
        return tags_dict
    
    def get_audio_duration(self, mp3_file: str) -> float:
        """
        Get duration of audio file in seconds.
        
        Args:
            mp3_file: Path to MP3 file
            
        Returns:
            Duration in seconds, or 0 if error
        """
        try:
            from mutagen.mp3 import MP3
            audio = MP3(mp3_file)
            return audio.info.length
        except Exception as e:
            self._log(f"Error getting audio duration: {e}", "DEBUG")
            # Fallback: estimate from file size (MP3 at 128kbps ≈ 1MB per minute)
            try:
                filesize = os.path.getsize(mp3_file)
                return (filesize / (1024 * 1024)) * 60
            except:
                return 0
    
    def split_audio(self,
                   input_file: str,
                   output_file: str,
                   start_seconds: float,
                   end_seconds: Optional[float] = None) -> bool:
        """
        Split audio file using FFmpeg.
        
        Args:
            input_file: Path to input MP3 file
            output_file: Path to output MP3 file
            start_seconds: Start time in seconds
            end_seconds: End time in seconds (None = to end of file)
            
        Returns:
            True if split successful
        """
        try:
            # Build FFmpeg command
            cmd = ['ffmpeg', '-i', input_file]
            
            # Add start time
            cmd.extend(['-ss', str(start_seconds)])
            
            # Add duration if end time specified
            if end_seconds is not None:
                duration = end_seconds - start_seconds
                cmd.extend(['-t', str(duration)])
            
            # Output settings
            cmd.extend([
                '-acodec', 'copy',  # Copy codec (fast, no re-encoding)
                '-y',  # Overwrite output file
                output_file
            ])
            
            # Run FFmpeg
            result = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                self._log(f"Audio split successful: {os.path.basename(output_file)}", "INFO")
                return True
            else:
                error = result.stderr.decode('utf-8', errors='ignore')
                self._log(f"FFmpeg split error: {error}", "ERROR")
                return False
        
        except subprocess.TimeoutExpired:
            self._log("FFmpeg split timeout", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error splitting audio: {e}", "ERROR")
            return False
    
    def merge_audio_files(self, input_files: list, output_file: str) -> bool:
        """
        Merge multiple audio files into one.
        
        Args:
            input_files: List of input MP3 file paths
            output_file: Path to output MP3 file
            
        Returns:
            True if merge successful
        """
        if not input_files:
            return False
        
        if len(input_files) == 1:
            # Just copy single file
            try:
                import shutil
                shutil.copy2(input_files[0], output_file)
                return True
            except Exception as e:
                self._log(f"Error copying file: {e}", "ERROR")
                return False
        
        try:
            # Create temporary file list for FFmpeg
            list_file = output_file + '.list'
            with open(list_file, 'w') as f:
                for input_file in input_files:
                    # FFmpeg concat requires specific format
                    f.write(f"file '{os.path.abspath(input_file)}'\n")
            
            # Build FFmpeg command
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', list_file,
                '-c', 'copy',
                '-y',
                output_file
            ]
            
            # Run FFmpeg
            result = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=600  # 10 minute timeout
            )
            
            # Clean up list file
            try:
                os.remove(list_file)
            except:
                pass
            
            if result.returncode == 0:
                self._log(f"Audio merge successful: {os.path.basename(output_file)}", "INFO")
                return True
            else:
                error = result.stderr.decode('utf-8', errors='ignore')
                self._log(f"FFmpeg merge error: {error}", "ERROR")
                return False
        
        except Exception as e:
            self._log(f"Error merging audio: {e}", "ERROR")
            return False
    
    def trim_silence(self, input_file: str, output_file: str, threshold: str = "-50dB") -> bool:
        """
        Trim silence from beginning and end of audio file.
        
        Args:
            input_file: Path to input MP3 file
            output_file: Path to output MP3 file
            threshold: Silence threshold (e.g., "-50dB")
            
        Returns:
            True if trim successful
        """
        try:
            cmd = [
                'ffmpeg',
                '-i', input_file,
                '-af', f'silenceremove=start_periods=1:start_silence=0.1:start_threshold={threshold}:'
                       f'stop_periods=1:stop_silence=0.1:stop_threshold={threshold}',
                '-acodec', 'libmp3lame',
                '-ab', '128k',
                '-y',
                output_file
            ]
            
            result = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=300
            )
            
            if result.returncode == 0:
                self._log(f"Silence trimmed: {os.path.basename(output_file)}", "INFO")
                return True
            else:
                return False
        
        except Exception as e:
            self._log(f"Error trimming silence: {e}", "ERROR")
            return False
    
    def check_ffmpeg_available(self) -> bool:
        """
        Check if FFmpeg is available.
        
        Returns:
            True if FFmpeg is installed
        """
        try:
            result = subprocess.run(
                ['ffmpeg', '-version'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5
            )
            return result.returncode == 0
        except:
            return False
