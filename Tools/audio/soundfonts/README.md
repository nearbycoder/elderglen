# Soundfonts (not committed)

The music generators render MIDI through FluidSynth with a General MIDI soundfont.
The soundfont files are large (~215 MB) and gitignored; download them with:

```sh
Tools/audio/fetch_soundfont.sh
```

| File | Version | Source | Licence |
|---|---|---|---|
| `musescore_general/MuseScore_General.sf2` | 0.2.0 (13 May 2020) | https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/ | MIT (see `musescore_general/MuseScore_General_License.md`; derived from FluidR3 by Frank Wen, FluidR3Mono by Michael Cowgill, adapted by S. Christian Collins) |

SHA-256 of the sf2 we rendered with:
`ee51d2c4b1525e70f19a45909c4fd7a2e26d91d115fa89dbf5a6bc413d8b9bf3`

The MIT licence requires the acknowledgements above to travel with derivative works; keep
`MuseScore_General_License.md` next to the sf2 and credit "MuseScore_General soundfont (MIT,
FluidR3 by Frank Wen et al.)" in the game credits.
