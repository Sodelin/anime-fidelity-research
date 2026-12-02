# Tenchi Muyo! GXP edition comparison

**Both editions display at 4:3.** The 720×480 sxales files use an 8:9 pixel aspect ratio. At the same displayed height as the 640×480 Exiled-Destiny files, 720 × 8/9 gives an equivalent width of 640. The framing differs slightly within that canvas.

[Open the interactive comparison](index.html) from a local checkout or a static website. The page offers side-by-side viewing and a keyboard-accessible wipe.

## Courtyard · Episode 7

**Left** Exiled-Destiny at 01:34.011 · **Right** sxales at 01:32.884

![Courtyard comparison. Exiled-Destiny on the left, sxales on the right.](local-evidence/e07-2-pair.webp)

The foliage and narrow architectural lines look more defined in the sxales sample. Look just above the figure at the climbing plants. A thin near-black strip appears at the top and left of the sxales frame. The architectural edges also sit a little differently inside the frame.

## Star field · Episode 25

**Left** Exiled-Destiny at 00:05.005 · **Right** sxales at 00:05.464

![Star field comparison. Exiled-Destiny on the left, sxales on the right.](local-evidence/e25-1-pair.webp)

More faint stars are visible in the sxales sample. Some of the outline transitions also appear stronger. The stills do not establish whether these differences came from the disc master, encoding, or filtering.

## Observations

| Episode and scene | Exiled-Destiny timestamp | sxales timestamp | sxales dark edge at 640×480 |
| --- | --- | --- | --- |
| 07 · Fan close-up | 01:13.991 | 01:14.324 | 2 px top, 1 px left |
| 07 · Courtyard | 01:34.011 | 01:32.884 | 2 px top, 1 px left |
| 25 · Star field | 00:05.005 | 00:05.464 | 3 px top, 2 px left, 3 px right |
| 25 · Terrace | 01:41.018 | 01:44.521 | 3 px top, 1 px left |

The edge rule counts consecutive rows or columns where at least 94% of sampled grayscale pixels are below 25 on the 0–255 scale, ignoring 24 pixels at each end of the edge. None of the four Exiled-Destiny frames met that threshold. These numbers describe the visible dark bands after display normalization. Determining how much original artwork each master cropped requires a known common reference or a wider registered comparison.

In these scenes, I prefer sxales for background and line definition. A full quality judgment would also need motion, cadence, compression, and a broader sample. In episodes 7 and 25, Exiled-Destiny carries English 5.1 AC-3 and Japanese stereo AC-3. sxales carries English stereo AC-3 and Japanese stereo FLAC. The visual preference leaves a practical reason to keep both editions.

## Method

1. Read the local torrent metadata and resume bitfield. At the time of the test, sxales was complete, while Exiled-Destiny reported 8,991 of 9,740 pieces. For each sampled episode and edition, rehash each piece used against the original torrent SHA-1, including pieces that cross a file boundary. Feed only the resulting contiguous, verified prefix into FFmpeg.
2. Match nearby shots on 4 fps, 32×24 luma fingerprints, then refine inside a short window of native frames. Confirm subject pose and framing visually. The four matching scores ranged from 0.981 to 0.996. Luma correlation helped find a corresponding frame and serves no role in scoring image quality. Small differences in pose and expression are still visible, especially in the terrace sample.
3. Normalize each frame to a 640×480 square-pixel display canvas using bicubic scaling where required. FFmpeg applies its normal decoded video-to-RGB conversion. Save lossless WebP exactly as viewed. The overlays display the original relative framing without registration or cropping.

### Reproduce the panels

The script works from local episode files, the corresponding `.torrent` metadata, and qBittorrent `.fastresume` snapshots. It requires Python 3.10 or newer, NumPy, Pillow, and FFmpeg on PATH. Even if the resume state advertises a piece as available, the script hashes the bytes before decoding. Each argument ending in `--*-dir` points to the directory that directly contains that release’s episodes.

```sh
python compare.py \
  --exiled-torrent /path/to/exiled.torrent \
  --exiled-resume /path/to/exiled.fastresume \
  --exiled-dir /path/to/exiled-episodes \
  --sxales-torrent /path/to/sxales.torrent \
  --sxales-resume /path/to/sxales.fastresume \
  --sxales-dir /path/to/sxales-episodes \
  --out local-evidence
```

[Comparison code](compare.py) · [Machine-readable sample evidence](local-evidence/evidence.json)

Video stills are from *Tenchi Muyo! GXP* and are reproduced here for direct edition comparison.
