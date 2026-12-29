import math

import pytest

from stellar_relativity.catalog import find
from stellar_relativity.doppler import frequency_ratio
from stellar_relativity.lorentz import lorentz_factor
from stellar_relativity.relativistic_rocket import flip_and_burn
from stellar_relativity.roundtrip import (
    coast_profile,
    format_roundtrip,
    rocket_profile,
    roundtrip,
    roundtrip_for_distance,
)
from stellar_relativity.travel import travel_times


def test_near_zero_speed_age_gap_vanishes():
    # As beta -> 0, gamma -> 1, so the twins reunite the same age.
    result = roundtrip_for_distance(4.0, outbound=1e-8)
    assert result.age_gap_years == pytest.approx(0.0, abs=1e-6)
    assert result.outbound.gamma == pytest.approx(1.0, abs=1e-12)


def test_textbook_08c_four_light_years():
    # Classic twin-paradox numbers: 4 ly at 0.8 c -> 10 yr Earth, 6 yr ship.
    result = roundtrip_for_distance(4.0, outbound=0.8)
    assert result.earth_time_years == pytest.approx(10.0)
    assert result.proper_time_years == pytest.approx(6.0)
    assert result.age_gap_years == pytest.approx(4.0)
    assert result.outbound.gamma == pytest.approx(lorentz_factor(0.8))


def test_coast_legs_match_one_way_travel():
    star = find("Proxima Centauri")
    one_way = travel_times(star.distance_ly, 0.9)
    result = roundtrip("Proxima Centauri", outbound=0.9)
    assert result.outbound.earth_time_years == pytest.approx(one_way.earth_time_years)
    assert result.outbound.proper_time_years == pytest.approx(one_way.proper_time_years)
    assert result.inbound.earth_time_years == pytest.approx(one_way.earth_time_years)
    assert result.inbound.proper_time_years == pytest.approx(one_way.proper_time_years)
    assert result.earth_time_years == pytest.approx(2.0 * one_way.earth_time_years)
    assert result.proper_time_years == pytest.approx(2.0 * one_way.proper_time_years)


def test_rocket_legs_match_one_way_flip_and_burn():
    star = find("Sirius A")
    one_way = flip_and_burn(star.distance_ly, g_force=1.0)
    result = roundtrip("Sirius A", outbound=rocket_profile(1.0))
    assert result.outbound.earth_time_years == pytest.approx(one_way.earth_time_years)
    assert result.outbound.proper_time_years == pytest.approx(one_way.ship_time_years)
    assert result.inbound.earth_time_years == pytest.approx(one_way.earth_time_years)
    assert result.inbound.proper_time_years == pytest.approx(one_way.ship_time_years)


def test_stay_adds_equally_to_both_clocks():
    bare = roundtrip("Tau Ceti", outbound=0.5, stay_years=0.0)
    stayed = roundtrip("Tau Ceti", outbound=0.5, stay_years=3.0)
    assert stayed.earth_time_years == pytest.approx(bare.earth_time_years + 3.0)
    assert stayed.proper_time_years == pytest.approx(bare.proper_time_years + 3.0)
    assert stayed.age_gap_years == pytest.approx(bare.age_gap_years)
    assert stayed.stay.doppler_factor == pytest.approx(1.0)
    assert stayed.stay.broadcasts_received_years == pytest.approx(3.0)


def test_return_year_uses_departure_year_plus_earth_time():
    result = roundtrip("Vega", outbound=0.9, departure_year=2026)
    assert result.return_year == pytest.approx(2026 + result.earth_time_years)


def test_coast_doppler_matches_frequency_ratio():
    result = roundtrip_for_distance(4.0, outbound=0.8)
    assert result.outbound.doppler_factor == pytest.approx(frequency_ratio(0.8))
    assert result.inbound.doppler_factor == pytest.approx(frequency_ratio(-0.8))
    assert result.outbound.doppler_factor < 1.0
    assert result.inbound.doppler_factor > 1.0


def test_broadcasts_are_doppler_explanation_of_twin_paradox():
    # Outbound the traveller hears fewer Earth years than ship years; inbound,
    # more. The total equals Earth time, which exceeds ship time.
    result = roundtrip_for_distance(4.0, outbound=0.8, stay_years=2.0)
    assert result.outbound.broadcasts_received_years == pytest.approx(
        result.outbound.doppler_factor * result.outbound.proper_time_years
    )
    assert result.inbound.broadcasts_received_years == pytest.approx(
        result.inbound.doppler_factor * result.inbound.proper_time_years
    )
    assert result.outbound.broadcasts_received_years < result.outbound.proper_time_years
    assert result.inbound.broadcasts_received_years > result.inbound.proper_time_years
    assert result.broadcasts_received_years == pytest.approx(result.earth_time_years)
    # Textbook 0.8 c / 4 ly: outbound hears 1 Earth year, inbound hears 9.
    bare = roundtrip_for_distance(4.0, outbound=0.8)
    assert bare.outbound.broadcasts_received_years == pytest.approx(1.0)
    assert bare.inbound.broadcasts_received_years == pytest.approx(9.0)


def test_mixed_leg_profiles():
    result = roundtrip(
        "Proxima Centauri",
        outbound=coast_profile(0.6),
        inbound=rocket_profile(1.0),
        stay_years=1.0,
    )
    one_way_coast = travel_times(result.distance_ly, 0.6)
    one_way_rocket = flip_and_burn(result.distance_ly, 1.0)
    assert result.outbound.earth_time_years == pytest.approx(
        one_way_coast.earth_time_years
    )
    assert result.inbound.proper_time_years == pytest.approx(
        one_way_rocket.ship_time_years
    )
    assert result.age_gap_years > 0


def test_rocket_broadcasts_sum_to_earth_time():
    result = roundtrip("Sirius A", outbound=rocket_profile(1.0), stay_years=0.5)
    assert result.broadcasts_received_years == pytest.approx(result.earth_time_years)
    assert result.outbound.doppler_factor == pytest.approx(
        result.outbound.broadcasts_received_years / result.outbound.proper_time_years
    )


def test_format_roundtrip_contains_reunion_fields():
    text = format_roundtrip(roundtrip("Proxima Centauri", outbound=0.9, stay_years=2))
    assert "Proxima Centauri" in text
    assert "age gap" in text
    assert "return year" in text
    assert "Doppler factor" in text
    assert "broadcasts heard" in text


def test_invalid_inputs():
    with pytest.raises(ValueError):
        roundtrip_for_distance(0.0, outbound=0.5)
    with pytest.raises(ValueError):
        roundtrip_for_distance(4.0, outbound=0.0)
    with pytest.raises(ValueError):
        roundtrip_for_distance(4.0, outbound=0.5, stay_years=-1.0)
    with pytest.raises(KeyError):
        roundtrip("Betelgeuse", outbound=0.5)
    with pytest.raises(ValueError):
        coast_profile(1.0)


def test_unknown_profile_kind_rejected():
    from stellar_relativity.roundtrip import LegProfile

    with pytest.raises(ValueError):
        LegProfile(kind="warp", beta=0.5)


def test_inbound_defaults_to_outbound_profile():
    result = roundtrip_for_distance(10.0, outbound=0.4)
    assert result.inbound.beta == pytest.approx(0.4)
    slower = roundtrip_for_distance(10.0, outbound=0.4, inbound=0.2)
    assert slower.inbound.earth_time_years > slower.outbound.earth_time_years
    assert math.isfinite(slower.age_gap_years)
