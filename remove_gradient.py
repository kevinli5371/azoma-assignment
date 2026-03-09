#!/usr/bin/env python3
"""Remove background gradient from architecture diagram while leaving all content unchanged."""

from PIL import Image
from collections import deque

def color_distance(c1, c2):
    """Euclidean distance in RGB space."""
    return sum((a - b) ** 2 for a, b in zip(c1, c2)) ** 0.5

def get_background_mask_and_fill(img, tolerance=25):
    """
    Identify background pixels by flood-filling from the four corners.
    Returns (mask as set of (y,x), fill_color).
    """
    pixels = img.load()
    w, h = img.size
    background = set()
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    corner_colors = [pixels[cx, cy][:3] for cx, cy in corners]

    # Average of corner colors for uniform fill
    fill_color = (
        sum(c[0] for c in corner_colors) // 4,
        sum(c[1] for c in corner_colors) // 4,
        sum(c[2] for c in corner_colors) // 4,
    )

    for start_x, start_y in corners:
        start_color = pixels[start_x, start_y][:3]
        visited = set()
        stack = [(start_x, start_y)]
        visited.add((start_x, start_y))

        while stack:
            x, y = stack.pop()
            background.add((x, y))
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                    pc = pixels[nx, ny][:3]
                    if (color_distance(pc, start_color) <= tolerance or
                        any(color_distance(pc, cc) <= tolerance for cc in corner_colors)):
                        visited.add((nx, ny))
                        stack.append((nx, ny))

    return background, fill_color

def main():
    path = "assets/architecture-diagram.png"
    img = Image.open(path).convert("RGB")
    w, h = img.size

    background, fill_color = get_background_mask_and_fill(img, tolerance=28)

    out = img.copy()
    out_pixels = out.load()
    for (x, y) in background:
        out_pixels[x, y] = fill_color

    out.save(path)
    print(f"Saved. Uniform background RGB{fill_color}. Replaced {len(background)} pixels.")

if __name__ == "__main__":
    main()
