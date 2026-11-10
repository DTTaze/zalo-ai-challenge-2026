from pathlib import Path
import os

audio_dir = Path("LifeMate/datasets/train+public_test/train/audio")
if audio_dir.exists():
    wavs = list(audio_dir.glob("*.wav"))
    print(f"Total wavs in train/audio: {len(wavs)}")
    if wavs:
        print(f"Sample wav: {wavs[0].name}, size: {os.path.getsize(wavs[0])} bytes")
else:
    print("train/audio does not exist locally")
