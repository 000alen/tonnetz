"""Tests for serial module."""

import pytest

from tonnetz.core.pitch import PitchClass
from tonnetz.core.serial import (
    ToneRow,
    derive_from_hexachord,
    all_transpositions,
    all_inversions,
    all_retrogrades,
    all_retrograde_inversions,
)


# A simple palindromic test row: P_0 reversed equals P_0 transposed by 6
PALINDROMIC = ToneRow((
    0, 1, 2, 3, 4, 5, 11, 10, 9, 8, 7, 6
))

# Schoenberg Op. 33a row (a classic example)
SCH_OP33A = ToneRow((
    10, 5, 0, 11, 9, 6, 1, 3, 7, 8, 2, 4
))


class TestConstruction:
    def test_valid(self):
        row = ToneRow(tuple(range(12)))
        assert len(row) == 12

    def test_missing_pc_raises(self):
        with pytest.raises(ValueError):
            ToneRow((0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10))  # repeats 10

    def test_too_short_raises(self):
        with pytest.raises(ValueError):
            ToneRow((0, 1, 2))

    def test_from_iterable(self):
        row = ToneRow.from_iterable([PitchClass(i) for i in range(12)])
        assert row.pitches == tuple(range(12))


class TestForms:
    def test_transpose(self):
        row = ToneRow(tuple(range(12)))
        t = row.transpose(3)
        assert t.pitches == tuple((i + 3) % 12 for i in range(12))

    def test_invert_around_first(self):
        row = ToneRow((0, 2, 4, 5, 7, 9, 11, 1, 3, 6, 8, 10))
        inv = row.invert()
        # first pitch unchanged
        assert inv.pitches[0] == row.pitches[0]
        # second pitch is mirror through 0 of the second pitch
        assert inv.pitches[1] == (2 * 0 - 2) % 12

    def test_retrograde(self):
        row = ToneRow(tuple(range(12)))
        r = row.retrograde()
        assert r.pitches == tuple(range(11, -1, -1))

    def test_retrograde_inversion(self):
        row = ToneRow(tuple(range(12)))
        ri = row.retrograde_inversion()
        # RI = R(I(P)); since I(0,1,...,11) = (0,11,10,...,1) ->
        # R of that = (1,2,...,11,0)
        expected = tuple([(2 * 0 - p) % 12 for p in range(12)][::-1])
        assert ri.pitches == expected


class TestPNRetc:
    def test_p0(self):
        # row.P(0) puts the first pitch on 0
        row = ToneRow((5, 6, 7, 8, 9, 10, 11, 0, 1, 2, 3, 4))
        p0 = row.P(0)
        assert p0.pitches[0] == 0

    def test_i0(self):
        row = ToneRow(tuple(range(12)))
        i0 = row.I(0)
        assert i0.pitches[0] == 0

    def test_r0(self):
        # R(n) is the retrograde of P(n). R_0 starts with the LAST pitch of P_0.
        row = ToneRow(tuple(range(12)))
        r0 = row.R(0)
        assert r0.pitches == tuple(range(11, -1, -1))


class TestMatrix:
    def test_dimensions(self):
        m = PALINDROMIC.matrix()
        assert len(m) == 12
        assert all(len(row) == 12 for row in m)

    def test_top_left_is_first(self):
        m = PALINDROMIC.matrix()
        assert m[0][0] == PALINDROMIC.pitches[0]

    def test_top_row_is_p0(self):
        m = PALINDROMIC.matrix()
        assert tuple(m[0]) == PALINDROMIC.pitches

    def test_left_column_is_i0(self):
        m = PALINDROMIC.matrix()
        i0 = PALINDROMIC.invert().pitches
        assert tuple(row[0] for row in m) == i0


class TestCombinatoriality:
    def test_selfsimilar_not_combinatorial(self):
        # A row's first hex and SAME row's first hex aren't disjoint
        row = ToneRow(tuple(range(12)))
        assert not row.is_combinatorial_with(row)

    def test_chromatic_combinatorial(self):
        # P0 = 0..11; first hex = {0..5}. Find a transposition where the
        # first hex is {6..11}. P6: (6,7,8,9,10,11,...) -> first hex = {6..11}. yes.
        row = ToneRow(tuple(range(12)))
        partner = row.P(6)
        assert row.is_combinatorial_with(partner)

    def test_partners_nonempty(self):
        row = ToneRow(tuple(range(12)))
        partners = row.all_combinatorial_partners()
        assert len(partners) > 0


class TestPalindrome:
    def test_palindromic_row(self):
        # This row's retrograde is a T6 transposition of itself
        assert PALINDROMIC.is_palindrome()

    def test_chromatic_not_palindrome(self):
        # 0 1 2 ... 11 reversed is 11 ... 0; not a transposition of the original.
        row = ToneRow(tuple(range(12)))
        # Actually 0..11 reversed = 11..0; (11..0) + n = 0..11 only if n=1 and reorder...
        # but we keep ordering, so it's not a transposition.
        assert not row.is_palindrome()


class TestDerive:
    def test_derive_from_hex(self):
        hex_ = [0, 1, 4, 5, 8, 9]
        row = derive_from_hexachord(hex_)
        assert set(row.pitches[:6]) == set(hex_)
        assert set(row.pitches[6:]) == {2, 3, 6, 7, 10, 11}

    def test_invalid_hex_raises(self):
        with pytest.raises(ValueError):
            derive_from_hexachord([0, 1, 2])  # only 3 elements


class TestAllForms:
    def test_count(self):
        row = ToneRow(tuple(range(12)))
        assert len(all_transpositions(row)) == 12
        assert len(all_inversions(row)) == 12
        assert len(all_retrogrades(row)) == 12
        assert len(all_retrograde_inversions(row)) == 12
