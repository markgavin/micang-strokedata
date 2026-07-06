# Mícáng stroke data

Stroke-order data (outlines + centreline medians) for Chinese characters, as used by the
[Mícáng](https://github.com/markgavin/micang) character-learning app. This repository exists to make
the **modified** stroke data freely available under the Arphic Public License, as that license
requires (see **License** below).

## Contents

| File | What it is |
|---|---|
| `Module_StrokeData.xojo_code` | The stroke data itself: for each character, every stroke's outline (the Kai shape) and median (centreline), in a compact packed text form, embedded as a Xojo module. |
| `gen_strokedata.py` | The script that produces the data from the upstream source. It documents exactly how the source was transformed. |
| `ARPHICPL.TXT` | The full Arphic Public License, verbatim. |

## Provenance

The stroke graphics are derived from the [**Make Me a Hanzi**](https://github.com/skishore/makemeahanzi)
project's `graphics.txt`, whose stroke shapes are in turn derived from the **Arphic PL UKai** font,
generously released by **Arphic Technology Co., Ltd.** under the **Arphic Public License**.

## Notice of modifications

Per Section 2 of the Arphic Public License, this is a notice of how and when the data was changed.
Starting from Make Me a Hanzi's `graphics.txt`, `gen_strokedata.py` transforms the stroke data as
follows (2026):

- Coordinates are **flipped to a top-left origin** and rescaled into a **0–1024** grid.
- Each stroke's **outline and median** are **re-encoded** into a compact form: 2 base64url
  characters per coordinate (4 per point), curves preserved as tagged segments (line / quadratic /
  cubic).
- Stroke **medians are simplified** with the Ramer–Douglas–Peucker algorithm to reduce point count.
- The per-character records are packed into a single string and embedded in a Xojo module.

To regenerate: obtain `graphics.txt` from Make Me a Hanzi and run
`GRAPHICS_TXT=graphics.txt python3 gen_strokedata.py` (see the script header for details).

## License

This stroke data is a derivative of Arphic-licensed font data and is therefore distributed under the
**Arphic Public License** — the full text is in [`ARPHICPL.TXT`](ARPHICPL.TXT). You are free to
copy, modify, and redistribute it under the same terms; if you modify it, you must in turn make your
modifications freely available under the Arphic Public License.

The Arphic Public License applies to the **stroke data in this repository**. It does not extend to
the Mícáng application itself, whose code and other content are separate works.

## Credits

- Stroke data: [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) (MIT-licensed code;
  Arphic-PL graphics).
- Original font: Arphic PL UKai, © Arphic Technology Co., Ltd., Arphic Public License.
