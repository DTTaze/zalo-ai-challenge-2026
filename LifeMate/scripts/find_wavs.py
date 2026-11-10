from pathlib import Path

root = Path("LifeMate")
for p in root.rglob("*.wav"):
    print("Found wav:", p)
    break
else:
    print("No wav found in LifeMate")
