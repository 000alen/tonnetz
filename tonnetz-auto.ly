\version "2.24.0"

\header {
  title = "Miniatura No. 2 — Tonnetz-Generated"
  subtitle = "Harmonic progression computed via Neo-Riemannian operations on the Tonnetz graph"
  subsubtitle = "Voice leading optimized by dynamic programming over voicing orbifold"
  composer = "Tonnetz Engine v0.1"
  tagline = "github.com/000alen/tonnetz"
}

global = {
  \key d \minor
  \time 4/4
  \tempo "Andante" 4 = 72
}

cello = \relative { \global \clef bass a'1 ais'1 a'1 a'1 ais'1 ais'1 a'1 a'1 f'1 f'1 fis'1 fis'1 fis'1 f'1 f'1 e'1 f'1 a'1 ais'1 a'1 a'1 \bar "|." }

viola = \relative { \global \clef alto d'1 d'1 cis'1 d'1 d'1 d'1 e'1 f'1 f1 f1 fis1 fis1 fis1 f1 f1 e1 f1 d'1 d'1 e'1 f'1 \bar "|." }

violinii = \relative { \global \clef treble f1 g1 e1 f1 f1 g1 a1 a1 d1 d1 d1 d1 d1 d1 c1 c1 d1 f1 g1 a1 a1 \bar "|." }

violini = \relative { \global \clef treble d1 d1 cis1 d1 d1 d1 cis1 d1 a,1 a,1 a,1 b,1 a,1 a,1 a,1 a,1 a,1 d1 d1 cis1 d1 \bar "|." }


\score {
  \new StaffGroup <<
    \new Staff \with { instrumentName = "Cello" } \cello
    \new Staff \with { instrumentName = "Viola" } \viola
    \new Staff \with { instrumentName = "Violin II" } \violinii
    \new Staff \with { instrumentName = "Violin I" } \violini
  >>
  \layout { }
  \midi { \tempo 4 = 72 }
}
