#!/usr/bin/env python3
"""
Remove faint grey background pattern from architecture diagram.
Only replaces near-white / very light grey pixels with solid white,
leaving all diagram elements (grey boxes, text, arrows) unchanged.
"""
from PIL import Image
import os

# Paths
script_dir = os.path.dirname(os.path.abspath(__file__))
assets_dir = os.path.join(script_dir, "assets")
input_path = os.path.join(assets_dir, "architecture-diagram.png")
output_path = os.path.join(assets_dir, "architecture-diagram-clean-bg.png")

# Threshold: pixels with R,G,B all >= this become pure white.
# 250 = only very faint pattern/white; keeps light grey boxes (~220-240) intact.
WHITE_THRESHOLD = 250

def main():
    img = Image.open(input_path).convert("RGB")
    w, h = img.size
    pixels = img.load()

    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            if r >= WHITE_THRESHOLD and g >= WHITE_THRESHOLD and b >= WHITE_THRESHOLD:
                pixels[x, y] = (255, 255, 255)

    img.save(output_path, "PNG")
    print(f"Saved: {output_path}")

if __name__ == "__main__":
    main()
