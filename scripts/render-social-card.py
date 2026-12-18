"""Derive the share card from the approved editorial wordmark; no new artwork.

Optional regeneration: Python 3.12 and Pillow (see editorial-v5/production).
The committed PNG is used by normal builds, without Python dependencies.
"""
from pathlib import Path
from hashlib import sha256
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "docs/editorial-v5/production/logo-original-render.png"
assert sha256(source.read_bytes()).hexdigest() == "6d3d8f9ea44e4f496fd50d54d3f3a3fefed3177e5c3141f6336f57f078250b16"
logo = Image.open(source).convert("RGBA")
logo = logo.crop(logo.getchannel("A").getbbox())
card = Image.new("RGB", (1200, 630), "#091F19")
card.paste(logo, ((1200-logo.width)//2, (630-logo.height)//2), logo)
target = ROOT / "public/brand/social-card-v1.png"
card.save(target, format="PNG", optimize=True)
print(target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())
