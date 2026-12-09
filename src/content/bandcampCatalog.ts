// Public catalogue checked against the artist's Bandcamp release/track pages, 2026-11-04.
// Counts are track positions within releases (not unique compositions or product SKUs).
// Preserve Bandcamp URL slugs, including historic spellings, rather than guessing corrections.
export const bandcampCatalog = [
  { id: "mozart-notturni", title: "Gottfried von Jacquin / Wolfgang Amadeus Mozart — Six Notturni (Canzonettas)", year: 2019, trackCount: 6, kind: "album", url: "https://432orchestra.bandcamp.com/album/wolfgang-amadeus-mozart-six-notturni-canzonetti" },
  { id: "quartet-part-2", title: "432 Hz Quartet Music — Part II", year: 2019, trackCount: 7, kind: "album", url: "https://432orchestra.bandcamp.com/album/432-hz-quartet-music-part-2" },
  { id: "christmas-live", title: "Have Yourself a 432 Hz Christmas — Live concert", year: 2018, trackCount: 12, kind: "album", url: "https://432orchestra.bandcamp.com/album/have-yourself-a-432-hz-christmas-live-concert" },
  { id: "mozart-kv136", title: "Wolfgang Amadeus Mozart — Divertimento in D major, K. 136 (125a): I. Allegro (rehearsal recording)", year: 2017, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/432-chamber-orchestra-w-a-mozart-divertimento-in-d-dur-kv-136-yanakiev-recording-from-rehearsal" },
  { id: "vivaldi-rehearsal", title: "Antonio Vivaldi — Concerto in G major, RV 151, ‘Alla rustica’ (rehearsal recording)", year: 2017, trackCount: 3, kind: "album", url: "https://432orchestra.bandcamp.com/album/432-chamber-orchestra-antonio-vivaldi-concerto-alla-ristica-in-g-rv-151-432-hz-yanakiev-recording-from-rehearsal" },
  { id: "quartet-original", title: "432 Hz Quartet Music — Part I", year: 2017, trackCount: 16, kind: "album", url: "https://432orchestra.bandcamp.com/album/432-hz-quartet-music" },
  { id: "bizet-carmen", title: "Georges Bizet — Carmen: Aragonaise (Prelude to Act IV)", year: 2016, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/g-bizet-entracte-suite-carmen-432-hz" },
  { id: "satie-gymnopedie", title: "Erik Satie — Gymnopédie No. 1", year: 2016, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/e-satie-gymnopedie-no-1-432-hz" },
  { id: "schubert-moment", title: "Franz Schubert — Moment musical in F minor, D 780, No. 3 (Op. 94, No. 3)", year: 2016, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/fr-schubert-moment-musicaux-no-3-d-780-432-hz" },
  { id: "bach-air", title: "Johann Sebastian Bach — Orchestral Suite No. 3 in D major, BWV 1068: II. Air", year: 2016, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/j-s-bach-2-air-orchestral-suite-no-3-432-hz" },
  { id: "elgar-elegy", title: "Edward Elgar — Elegy for Strings, Op. 58 (archive recording)", year: 2013, trackCount: 1, kind: "track", url: "https://432orchestra.bandcamp.com/track/edward-elgar-elegy-for-strings-op-58-432-hz" },
  { id: "vivaldi-demo", title: "Antonio Vivaldi — Concerto in G major, RV 151, ‘Alla rustica’ (demo recording)", year: 2013, trackCount: 3, kind: "album", url: "https://432orchestra.bandcamp.com/album/demo-vivaldi-antonio-concerto-in-g-alla-rustica-rv-151-432-hz-demo" }
] as const;

export const bandcampCatalogTrackCount = bandcampCatalog.reduce((sum, release) => sum + release.trackCount, 0);
export const bandcampCatalogueUrl = "https://432orchestra.bandcamp.com/music";
