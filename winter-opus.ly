\version "2.24.0"

\header {
  title = "L'Inverno"
  subtitle = "after Vivaldi — composed by Opus"
  composer = "Tonnetz / Clawdius"
  tagline = "github.com/000alen/tonnetz"
}

\paper { #(set-paper-size "letter") }

global = { \key f \minor \time 4/4 \tempo "Allegro non molto" 4 = 132 }

% ═══════════════════════════════════════════════════════
%  SOLO VIOLIN
% ═══════════════════════════════════════════════════════
solo = \relative c'' {
  \global \clef treble

  % ── SHIVERING (1-8): solo tacet ──
  R1*8

  % ── SOLO ENTRY (9-20): lyrical, tense, ornamented ──
  \mark \default
  f4.\p( g16 aes g4 f8 e
  | f4) r8 aes\<( g f e des
  | c4.\mf) c8( des e f g
  | aes4 g8 f e4 des8 c)
  | des4.\mp( e16 f e4 des8 c
  | bes4) r8 des(\< c bes aes g
  | f4.\f) f8( g aes bes c
  | des4 c8 bes aes4 g8 f
  | e4.\>) f16( g f4 e8 des
  | c2.\p) r4
  | aes'4.\mp( bes16 c bes4 aes8 g
  | f2.) r4

  % ── VIRTUOSO (21-36): 16th-note runs, circle of fifths ──
  \mark \default
  % Fm
  f16\f( g aes bes c des ees f ees des c bes aes g f ees)
  | f16( ees des c bes aes g f c'8) r r4
  % Bbm
  | bes16( c des ees f ges aes bes aes ges f ees des c bes aes)
  | bes16( aes ges f ees des c bes f'8) r r4
  % Eb
  | ees16( f g aes bes c des ees des c bes aes g f ees des)
  % Ab
  | aes16( bes c des ees f ges aes ges f ees des c bes aes ges)
  % Db
  | des16\<( ees f ges aes bes c des c bes aes ges f ees des c)
  % G dim → C
  | b16( c d e f g aes b c b aes g f e d c)
  % Back to Fm — dramatic arrival
  | f'4\ff r8 f,16( g aes bes c des ees f g aes)
  | bes4 r8 aes16( g f ees des c bes aes g f)
  | c16( des ees f g aes bes c des c bes aes g f ees des)
  | c4 r8 c16( des ees f g aes bes c des ees)
  % Cadential flourish
  | aes4\> r8 g16( f e f g aes g f e des)
  | c4.\p( des16 ees des4 c8 bes)
  | c4.( des16 c bes4 aes8 g)
  | f2 r2

  % ── STORM (37-48): dramatic tutti, highest register ──
  \mark \default
  f'16\ff( g aes g f ees des c bes aes g f ees des c bes)
  | aes16( bes c des ees f g aes bes c des ees f8) r
  | c,16( des ees f g aes bes c des ees f g aes bes c des)
  | ees4 des8 c bes4 aes8 g
  | f16( g aes bes c des c bes aes g f ees des c bes aes)
  | g16( aes bes c des ees f g aes g f ees des c bes aes)
  | g4.\<( aes16 bes c4 des8 ees)
  | f4.\ff( g16 aes bes4 aes8 g)
  | f16( ees des c bes aes g f e f g aes bes c des ees)
  | f4 r <f aes c>4 r
  | <c f aes c>2\fermata r2\fermata
  | R1
  \bar "|."
}

% ═══════════════════════════════════════════════════════
%  VIOLIN I (ripieno)
% ═══════════════════════════════════════════════════════
violinI = \relative c'' {
  \global \clef treble

  % ── SHIVERING: rapid repeated 16ths ──
  c16\pp c c c c c c c c c c c c c c c
  | c16 c c c c c c c c c c c c c c c
  | des16 des des des des des des des c16 c c c c c c c
  | c16 c c c c c c c c c c c c c c c
  | des16\< des des des des des des des des des des des des des des des
  | c16\p c c c c c c c c c c c c c c c
  | c16\> c c c c c c c c c c c c c c c
  | c16\pp c c c c c c c c4 r

  % ── SOLO ENTRY: sustained accompaniment ──
  <f aes>2\p <e g>
  | <f aes>2 <ees ges>
  | <ees g>2 <des f>
  | <c ees>2 <des f>4 <c ees>
  | <des f>2\mp <c ees>
  | <bes des>2 <aes c>
  | <aes c>2\mf <bes des>
  | <c ees>2 <aes c>
  | <g bes>2\> <aes c>
  | <g bes>2.\p r4
  | <aes c>2 <g bes>
  | <f aes>2. r4

  % ── VIRTUOSO: punctuating chords ──
  <f' aes c>4\f r r2
  | R1
  | <bes, des f>4 r r2
  | R1
  | <ees g bes>4 r <aes, c ees>4 r
  | <des f aes>4 r <des f>4 r
  | <c ees>4\< r <c ees>4 r
  | <b d g>4 r <c e g>4 r
  | <f aes c>4\ff r <f aes c>4 r
  | <f aes>4 r <f aes>4 r
  | <c ees g>4 r <c ees g>4 r
  | <c ees>4 r <c ees>4 r
  | <f aes c>4\> r <e g bes>4 r
  | <f aes>2\p <e g>
  | <f aes>2 <e g>
  | <f aes>2 r

  % ── STORM ──
  f16\ff f f f f f f f f f f f f f f f
  | aes16 aes aes aes aes aes aes aes aes aes aes aes aes8 r
  | ees16 ees ees ees ees ees ees ees ees ees ees ees ees ees ees ees
  | <c' ees>4 <bes des>8 <aes c> <g bes>4 <f aes>8 <e g>
  | f16 f f f f f f f f f f f f f f f
  | ees16 ees ees ees ees ees ees ees ees ees ees ees ees ees ees ees
  | <e g>4.\<( <f aes>16 <g bes> <aes c>4 <bes des>8 <c ees>)
  | <des f>4.\ff <c ees>8 <bes des>4 <aes c>
  | f16 f f f f f f f f f f f f f f f
  | <f aes c>4 r <f aes c>4 r
  | <c f aes c>2\fermata r2\fermata
  | R1
  \bar "|."
}

% ═══════════════════════════════════════════════════════
%  VIOLIN II
% ═══════════════════════════════════════════════════════
violinII = \relative c' {
  \global \clef treble

  % ── SHIVERING ──
  aes16\pp aes aes aes aes aes aes aes aes aes aes aes aes aes aes aes
  | aes16 aes aes aes aes aes aes aes g g g g g g g g
  | aes16 aes aes aes aes aes aes aes g g g g g g g g
  | aes16 aes aes aes aes aes aes aes aes aes aes aes aes aes aes aes
  | aes16\< aes aes aes bes bes bes bes bes bes bes bes bes bes bes bes
  | aes16\p aes aes aes aes aes aes aes g g g g g g g g
  | aes16\> aes aes aes aes aes aes aes g g g g g g g g
  | aes16\pp aes aes aes aes aes aes aes aes4 r

  % ── SOLO ENTRY ──
  c2\p bes
  | c2 bes
  | bes2 aes
  | g2 aes4 g
  | aes2\mp g
  | f2 ees
  | ees2\mf f
  | g2 ees
  | des2\> ees
  | des2.\p r4
  | ees2 des
  | c2. r4

  % ── VIRTUOSO ──
  <c' f>4\f r r2
  | R1
  | <f, bes>4 r r2
  | R1
  | <g bes>4 r <ees aes>4 r
  | <f aes>4 r <f aes>4 r
  | <ees g>4\< r <e g>4 r
  | <d g>4 r <e g>4 r
  | <c' f>4\ff r <c f>4 r
  | <c ees>4 r <c ees>4 r
  | <g bes>4 r <g bes>4 r
  | <g bes>4 r <g bes>4 r
  | <aes c>4\> r <g bes>4 r
  | c2\p bes
  | c2 bes
  | c2 r

  % ── STORM ──
  c16\ff c c c c c c c c c c c c c c c
  | ees16 ees ees ees ees ees ees ees ees ees ees ees ees8 r
  | c16 c c c c c c c c c c c c c c c
  | <ees g>4 <des f>8 <c ees> <bes des>4 <aes c>8 <g bes>
  | c16 c c c c c c c c c c c c c c c
  | bes16 bes bes bes bes bes bes bes bes bes bes bes bes bes bes bes
  | bes4.\<( c16 des ees4 f8 g)
  | <f aes>4.\ff <ees g>8 <des f>4 <c ees>
  | c16 c c c c c c c c c c c c c c c
  | <c f aes>4 r <c f aes>4 r
  | <aes c f>2\fermata r2\fermata
  | R1
  \bar "|."
}

% ═══════════════════════════════════════════════════════
%  VIOLA
% ═══════════════════════════════════════════════════════
viola = \relative c' {
  \global \clef alto

  % ── SHIVERING ──
  f,16\pp f f f f f f f f f f f f f f f
  | f16 f f f f f f f e e e e e e e e
  | f16 f f f f f f f e e e e e e e e
  | f16 f f f f f f f f f f f f f f f
  | f16\< f f f f f f f f f f f f f f f
  | f16\p f f f f f f f e e e e e e e e
  | f16\> f f f f f f f e e e e e e e e
  | f16\pp f f f f f f f f4 r

  % ── SOLO ENTRY ──
  aes2\p g
  | aes2 ges
  | g2 f
  | ees2 f4 ees
  | f2\mp ees
  | des2 c
  | c2\mf des
  | ees2 c
  | bes2\> c
  | bes2.\p r4
  | c2 bes
  | aes2. r4

  % ── VIRTUOSO ──
  aes'4\f r r2
  | R1
  | des,4 r r2
  | R1
  | ees4 r c4 r
  | des4 r des4 r
  | c4\< r c4 r
  | b4 r c4 r
  | aes'4\ff r aes4 r
  | aes4 r aes4 r
  | ees4 r ees4 r
  | ees4 r ees4 r
  | f4\> r e4 r
  | f2\p e
  | f2 e
  | f2 r

  % ── STORM ──
  aes16\ff aes aes aes aes aes aes aes aes aes aes aes aes aes aes aes
  | c16 c c c c c c c c c c c c8 r
  | g16 g g g g g g g g g g g g g g g
  | ees'4 des8 c bes4 aes8 g
  | aes16 aes aes aes aes aes aes aes aes aes aes aes aes aes aes aes
  | g16 g g g g g g g g g g g g g g g
  | g4.\<( aes16 bes c4 des8 ees)
  | aes4.\ff g8 f4 ees
  | aes,16 aes aes aes aes aes aes aes aes aes aes aes aes aes aes aes
  | <aes c f>4 r <aes c f>4 r
  | <f aes c>2\fermata r2\fermata
  | R1
  \bar "|."
}

% ═══════════════════════════════════════════════════════
%  CELLO / BASS
% ═══════════════════════════════════════════════════════
cello = \relative c {
  \global \clef bass

  % ── SHIVERING ──
  f8\pp r f r f r f r
  | f8 r f r c r c r
  | des8 r des r c r c r
  | f8 r f r f r f r
  | des8\< r des r des r des r
  | f8\p r f r c r c r
  | f8\> r f r c r c r
  | f8\pp r f r f4 r

  % ── SOLO ENTRY ──
  f2\p c
  | f2 c
  | c2 des
  | c2 des4 c
  | des2\mp c
  | bes2 aes
  | aes2\mf bes
  | c2 aes
  | bes2\> aes
  | ees2.\p r4
  | aes2 ees
  | f2. r4

  % ── VIRTUOSO ──
  f4\f r r2
  | R1
  | bes,4 r r2
  | R1
  | ees4 r aes,4 r
  | des4 r des4 r
  | c4\< r c4 r
  | g4 r c4 r
  | f4\ff r f4 r
  | f4 r f4 r
  | c4 r c4 r
  | c4 r c4 r
  | f4\> r c4 r
  | f2\p c
  | f2 c
  | f2 r

  % ── STORM ──
  f8\ff f f f f f f f
  | f8 f f f f f f r
  | c8 c c c c c c c
  | c4 des8 c bes4 aes8 g
  | f8 f f f f f f f
  | ees8 ees ees ees ees ees ees ees
  | c4.\<( des16 ees f4 g8 aes)
  | bes4.\ff c8 des4 c
  | f,8 f f f f f f f
  | <f c' f>4 r <f c' f>4 r
  | <f, c' f>2\fermata r2\fermata
  | R1
  \bar "|."
}

% ═══════════════════════════════════════════════════════
%  SCORE
% ═══════════════════════════════════════════════════════
\score {
  <<
    \new Staff \with {
      instrumentName = "Solo Vln."
      shortInstrumentName = "Solo"
      \magnifyStaff #(magstep 1)
    } \solo

    \new StaffGroup <<
      \new Staff \with { instrumentName = "Violin I" shortInstrumentName = "Vl.I" } \violinI
      \new Staff \with { instrumentName = "Violin II" shortInstrumentName = "Vl.II" } \violinII
      \new Staff \with { instrumentName = "Viola" shortInstrumentName = "Vla." } \viola
      \new Staff \with { instrumentName = "Cello" shortInstrumentName = "Vc." } \cello
    >>
  >>
  \layout {
    \context {
      \Score
      \override SpacingSpanner.base-shortest-duration = #(ly:make-moment 1/16)
    }
  }
  \midi { \tempo 4 = 132 }
}
