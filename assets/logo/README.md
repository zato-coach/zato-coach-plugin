# Zato logo

The mark is a comet that runs one lap of a running track, turned 45 degrees clockwise.

## Files

| File | Use |
|---|---|
| `zato-mark-light.svg` | Mark on light backgrounds, 32 px and up |
| `zato-mark-dark.svg` | Mark on dark backgrounds, 32 px and up |
| `zato-mark-small-light.svg` | Mark on light backgrounds, 24 px and below |
| `zato-mark-small-dark.svg` | Mark on dark backgrounds, 24 px and below |
| `zato-lockup-light.svg` | Mark and wordmark on light backgrounds |
| `zato-lockup-dark.svg` | Mark and wordmark on dark backgrounds |
| `favicon.svg` | Small cut. Switches color with `prefers-color-scheme` |
| `../icon.svg` | Copy of `zato-mark-light.svg` for the desktop shortcut |

At 24 px and below the thin tail of the full cut disappears. Use the small cut there.

## Palette

| Name | Hex | Use |
|---|---|---|
| Petrol | `#0E6F78` | Mark on light backgrounds |
| Lagoon | `#5FD0CC` | Mark on dark backgrounds only |
| Ink | `#132326` | Wordmark on light backgrounds |
| Mist ink | `#E6F0EE` | Wordmark on dark backgrounds |

## Editing

Each mark is one filled path in an unrotated track frame. The `translate(...) rotate(45 32 32)` transform turns and centers it. The wordmark is monoline strokes.

The mark paths are copied into several files. Change all copies together:

- Full cut: `zato-mark-light.svg`, `zato-mark-dark.svg`, both lockups, `../icon.svg`.
- Small cut: `zato-mark-small-light.svg`, `zato-mark-small-dark.svg`, `favicon.svg`.
