# Audio identification — 2026-12-09

Scope: read-only analysis on Lenovo of actual stereo PCM WAV files inside Catalogue_DART_v1_3_WAV_ONLY_V4_1_20261208. No original audio altered, no broadcast licence implied. Two executed SentinelX jobs: job_f6542a24a44a (full-track chroma and exploratory alignment) and job_8a59633b186c4f27bb5b7357be00567b (time-locked opening comparison). This is computational listening/score-reference comparison, not a human listening report.

## Method
FFmpeg decoded mono at 11025 Hz for analysis only. Hann-window 4096-point FFT, local spectral peaks with parabolic interpolation mapped to semitones relative to A = 432 Hz. Full-track hop 2048 samples; opening analysis hop 1024. Normalised chroma, low-frequency chroma and octave-resolved peak features. Opening reference MIDI notes with onset/duration were compared across tempo grid 48–198 BPM in steps of 3, with small offset and local timing jitter; weighted cosine similarity (0.55 chroma, 0.25 bass, 0.20 octave-resolved spectral template). Scores are heuristic similarities, not probabilities or independent score certification. Exploratory unconstrained sequence alignment is susceptible to excessive dwell and cannot alone establish identity.

## Bach, Quartet Part II track 01
WAV SHA-256 e9ac3f67f7b2457f54c205af3f233ec50ac2bfce5a350b009799252c57b4e7f9. Duration 215.509 s. Six four-part harmonisations of Jesu, meine Freude from Craig Sapp's corpus (096, 138, 263, 283, 324, 356) yielded weak/non-distinctive exploratory alignment: best 0.6216, BWV 358 with seven-semitone shift; next 0.6156 BWV 87/7. This did not justify identifying a particular Crüger-melody setting.
Alternative BWV 147: George Pollen reference MIDI https://classicalmidi.co.uk/707gpjesuj.mid, linked from https://classicalmidi.co.uk/bach.htm. Time-locked opening score 0.78347 at estimated 66 BPM, zero transposition, 97 eligible reference events. This supports BWV 147 strongly; comparison metrics across different tests are not directly interchangeable. The two chorale movements VI and X share music; the standard X title is chosen for instrumental arrangement, not inferred from sung text.
Reference https://www.bachvereniging.nl/en/bwv/bwv-147 and https://bach-chorales.com/ChoraleTuneIndex.htm. Full score coverage not certified.

## Mozart K. 136
WAV SHA-256 f84fea060739d156f413743e8639d1791b73d6f98c42f88507abde6c271a4eb4. Duration 245.942 s.
Three George Pollen reference MIDI files, linked on https://classicalmidi.co.uk/mozart.htm: https://classicalmidi.co.uk/music1/1786gpk136a.mid ; https://classicalmidi.co.uk/music1/1787gpk136b.mid ; https://classicalmidi.co.uk/music1/1788gpk136c.mid .
Exploratory opening alignment I 0.7372, II 0.6258, III 0.7335 (not decisive). Time-locked I 0.72799 at estimated 144 BPM, 124 eligible events; II 0.44514 at 75 BPM, 79 events; III produced no eligible tempo-grid result due sparse early events and coverage criterion, so cannot report a numerical rejection. I opening supported by the NMA score (https://kv.mozarteum.at/en/work/2346, NMA IV/12/6, p. 3) and MIDI timing. Keep rehearsal excerpt qualification until full coverage is established.

## Brahms, Quartet II track 04
WAV SHA-256 b8d779d607c0a58baa6ba50b5c876bbd750786613845225f00bd9018562486be. Duration 214.730 s. Pearson correlation with Krumhansl-style key profiles: whole G minor 0.7358, G major 0.6732; first ~30s G minor 0.7680; last ~20s G minor 0.6345. This supports recorded G minor (not F-sharp minor). Source edition distinction https://repertoire-explorer.musikmph.de/prefaces/4638.html. No arranger attribution inferred from the key.

## Bizet
WAV SHA-256 cdef30a0fb4d578ce94ae1821dba500a32048c4921bf7e96b5b2aca6fa898af8. Duration 131.694 s. Previous local editorial_evidence.json reports comparative three-candidate chroma 0.4698 Aragonaise, 0.3915 Intermezzo, 0.3915 Les Dragons; DTW scores 0.3130, 0.0791, 0.1019 respectively; margin over four shuffled-block controls 0.0801 for Aragonaise. New time-locked opening score 0.55496 at 126 BPM, zero transposition, 52 eligible events with https://www.flutetunes.com/tunes/bizet-carmen-aragonaise.mid (linked from https://www.flutetunes.com/tunes.php?id=560). Monophonic reference vs polyphonic arrangement limits the score. Retain high-confidence candidate designation, not complete score proof. Owner recalls a Russian arranger; identity unverified.

## Status
These four registry decisions are committed. The scripts were transient tool executions, not a committed executable reproduction package; parameter description, source URLs, input hashes and measured results are preserved here. No claim that V5 artwork or radio ZIPs were generated or that all 49 recordings are independently score-certified.
