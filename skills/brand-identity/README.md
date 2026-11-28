# brand-identity

Naming and brand assets for software projects: name selection with availability checks, an SVG icon master, light and dark wordmarks, raster and platform icon exports, and a README header that switches with the viewer's theme.

## Use

Loads automatically when the agent names a project or creates or reviews its logo, icon, or brand assets. Examples:

- "Pick a name for this tool and make a logo."
- "Add dark-mode branding to the README."

## Requirements

- An SVG-to-PNG renderer (for example `resvg`, Inkscape, or a headless browser) to export rasters.

## Results

`docs/brand/` with the master SVG, wordmarks, exports, and a `README.md` describing them, plus a themed logo at the top of the project README.
