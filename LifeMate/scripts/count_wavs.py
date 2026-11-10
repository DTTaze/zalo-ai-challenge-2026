from pathlib import Path

train_audio = Path("LifeMate/datasets/train+public_test/train/audio")
wavs = list(train_audio.rglob("*.wav"))
print(f"Total wavs in train/audio: {len(wavs)}")
public_audio = Path("LifeMate/datasets/train+public_test/public_test/audio")
pub_wavs = list(public_audio.rglob("*.wav"))
print(f"Total wavs in public_test/audio: {len(pub_wavs)}")
