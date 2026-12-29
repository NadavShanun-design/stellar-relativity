"""Twin-paradox round trip: Earth → catalog star → Earth.

Each leg is either a constant-velocity coast (``travel.py``) or a constant-g
flip-and-burn (``relativistic_rocket.py``). Distances come from the nearby-star
catalog. The age gap at reunion is the classic twin paradox; the Doppler
account of that gap is the Earth-years of broadcasts the traveller receives
on the way out versus the way home.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Union

from .catalog import Star, find
from .doppler import frequency_ratio
from .lighttravel import light_travel_years
from .lorentz import lorentz_factor, validate_beta
from .relativistic_rocket import flip_and_burn
from .report import DEFAULT_OBSERVATION_YEAR
from .travel import travel_times

ProfileLike = Union["LegProfile", float, int]


@dataclass(frozen=True)
class LegProfile:
    """How one leg of the trip is flown.

    ``kind`` is ``"coast"`` (fixed ``beta``) or ``"rocket"`` (constant ``g_force``
    flip-and-burn). ``beta`` and ``g_force`` are ignored for the other kind.
    """

    kind: str
    beta: Optional[float] = None
    g_force: Optional[float] = None

    def __post_init__(self) -> None:
        kind = self.kind.strip().casefold()
        object.__setattr__(self, "kind", kind)
        if kind == "coast":
            if self.beta is None:
                raise ValueError("coast profile requires beta")
            object.__setattr__(self, "beta", float(validate_beta(self.beta)))
            if self.beta == 0:
                raise ValueError("beta must be > 0 to make the trip in finite time")
        elif kind == "rocket":
            g = 1.0 if self.g_force is None else float(self.g_force)
            if g <= 0:
                raise ValueError("g_force must be positive")
            object.__setattr__(self, "g_force", g)
        else:
            raise ValueError(
                f"unknown leg profile kind {self.kind!r}; use 'coast' or 'rocket'"
            )


def coast_profile(beta: float) -> LegProfile:
    """Coast at a fixed fraction ``beta`` of light speed."""
    return LegProfile(kind="coast", beta=beta)


def rocket_profile(g_force: float = 1.0) -> LegProfile:
    """Constant-g flip-and-burn at ``g_force`` Earth gravities."""
    return LegProfile(kind="rocket", g_force=g_force)


def as_profile(
    profile: Optional[ProfileLike],
    default: Optional[LegProfile] = None,
) -> LegProfile:
    """Normalise a profile, a bare coast speed, or ``None`` (use ``default``)."""
    if profile is None:
        if default is None:
            return coast_profile(0.9)
        return default
    if isinstance(profile, LegProfile):
        return profile
    return coast_profile(float(profile))


@dataclass(frozen=True)
class LegResult:
    """Times, Doppler factor and received broadcasts for one leg or the stay."""

    name: str
    profile: Optional[LegProfile]
    distance_ly: float
    earth_time_years: float
    proper_time_years: float
    doppler_factor: float
    broadcasts_received_years: float
    beta: Optional[float] = None
    gamma: Optional[float] = None
    peak_beta: Optional[float] = None
    peak_gamma: Optional[float] = None

    @property
    def years_saved(self) -> float:
        """How many fewer years this segment ages the traveller vs. Earth."""
        return self.earth_time_years - self.proper_time_years


@dataclass(frozen=True)
class RoundTripResult:
    """Full Earth → star → Earth itinerary and the twin-paradox reunion."""

    star_name: str
    distance_ly: float
    outbound: LegResult
    stay: LegResult
    inbound: LegResult
    departure_year: float
    return_year: float

    @property
    def earth_time_years(self) -> float:
        return (
            self.outbound.earth_time_years
            + self.stay.earth_time_years
            + self.inbound.earth_time_years
        )

    @property
    def proper_time_years(self) -> float:
        return (
            self.outbound.proper_time_years
            + self.stay.proper_time_years
            + self.inbound.proper_time_years
        )

    @property
    def age_gap_years(self) -> float:
        """Earth twin's age minus the traveller's age at reunion."""
        return self.earth_time_years - self.proper_time_years

    @property
    def broadcasts_received_years(self) -> float:
        """Earth years of broadcasts heard over the whole trip (equals Earth time)."""
        return (
            self.outbound.broadcasts_received_years
            + self.stay.broadcasts_received_years
            + self.inbound.broadcasts_received_years
        )


def _coast_leg(name: str, distance_ly: float, profile: LegProfile, outbound: bool) -> LegResult:
    trip = travel_times(distance_ly, profile.beta)
    # Receding from Earth redshifts its signals; approaching blueshifts them.
    signed_beta = profile.beta if outbound else -profile.beta
    doppler = frequency_ratio(signed_beta)
    light_years = light_travel_years(distance_ly)
    if outbound:
        broadcasts = trip.earth_time_years - light_years
    else:
        broadcasts = trip.earth_time_years + light_years
    return LegResult(
        name=name,
        profile=profile,
        distance_ly=float(distance_ly),
        earth_time_years=trip.earth_time_years,
        proper_time_years=trip.proper_time_years,
        doppler_factor=doppler,
        broadcasts_received_years=broadcasts,
        beta=trip.beta,
        gamma=trip.gamma,
    )


def _rocket_leg(name: str, distance_ly: float, profile: LegProfile, outbound: bool) -> LegResult:
    trip = flip_and_burn(distance_ly, g_force=profile.g_force)
    light_years = light_travel_years(distance_ly)
    if outbound:
        broadcasts = trip.earth_time_years - light_years
    else:
        broadcasts = trip.earth_time_years + light_years
    # Speed varies, so the reported Doppler factor is the proper-time average:
    # Earth-years of broadcasts received per ship-year.
    doppler = broadcasts / trip.ship_time_years
    return LegResult(
        name=name,
        profile=profile,
        distance_ly=float(distance_ly),
        earth_time_years=trip.earth_time_years,
        proper_time_years=trip.ship_time_years,
        doppler_factor=doppler,
        broadcasts_received_years=broadcasts,
        peak_beta=trip.peak_beta,
        peak_gamma=trip.peak_gamma,
        gamma=lorentz_factor(trip.peak_beta),
    )


def _fly_leg(name: str, distance_ly: float, profile: LegProfile, outbound: bool) -> LegResult:
    if profile.kind == "coast":
        return _coast_leg(name, distance_ly, profile, outbound)
    return _rocket_leg(name, distance_ly, profile, outbound)


def _stay_leg(stay_years: float) -> LegResult:
    if stay_years < 0:
        raise ValueError("stay_years must be non-negative")
    stay = float(stay_years)
    return LegResult(
        name="stay",
        profile=None,
        distance_ly=0.0,
        earth_time_years=stay,
        proper_time_years=stay,
        doppler_factor=frequency_ratio(0.0),
        broadcasts_received_years=stay,
        beta=0.0,
        gamma=lorentz_factor(0.0),
    )


def roundtrip_for_distance(
    distance_ly: float,
    outbound: Optional[ProfileLike] = None,
    inbound: Optional[ProfileLike] = None,
    stay_years: float = 0.0,
    departure_year: float = DEFAULT_OBSERVATION_YEAR,
    star_name: str = "",
) -> RoundTripResult:
    """Round trip over a given distance (light years), independent of the catalog."""
    if distance_ly <= 0:
        raise ValueError("distance_ly must be positive")

    out_profile = as_profile(outbound)
    in_profile = as_profile(inbound, default=out_profile)

    outbound_leg = _fly_leg("outbound", distance_ly, out_profile, outbound=True)
    stay_leg = _stay_leg(stay_years)
    inbound_leg = _fly_leg("inbound", distance_ly, in_profile, outbound=False)

    earth_total = (
        outbound_leg.earth_time_years
        + stay_leg.earth_time_years
        + inbound_leg.earth_time_years
    )
    return RoundTripResult(
        star_name=star_name,
        distance_ly=float(distance_ly),
        outbound=outbound_leg,
        stay=stay_leg,
        inbound=inbound_leg,
        departure_year=float(departure_year),
        return_year=float(departure_year) + earth_total,
    )


def roundtrip(
    star: Union[str, Star],
    outbound: Optional[ProfileLike] = None,
    inbound: Optional[ProfileLike] = None,
    stay_years: float = 0.0,
    departure_year: float = DEFAULT_OBSERVATION_YEAR,
) -> RoundTripResult:
    """Round trip from Earth to a catalog star and back.

    ``star`` is a catalog name or a ``Star``. Each leg profile may be a
    ``LegProfile``, a coast speed ``beta``, or ``None`` (coast at 0.9 c outbound,
    matching the outbound profile inbound).
    """
    target = find(star) if isinstance(star, str) else star
    return roundtrip_for_distance(
        target.distance_ly,
        outbound=outbound,
        inbound=inbound,
        stay_years=stay_years,
        departure_year=departure_year,
        star_name=target.name,
    )


def _profile_label(profile: Optional[LegProfile]) -> str:
    if profile is None:
        return "at rest"
    if profile.kind == "coast":
        return f"coast at {profile.beta * 100:.1f}% c"
    return f"flip-and-burn at {profile.g_force:g} g"


def _doppler_note(factor: float) -> str:
    if factor < 1.0 - 1e-12:
        return "redshift"
    if factor > 1.0 + 1e-12:
        return "blueshift"
    return "unshifted"


def roundtrip_lines(result: RoundTripResult) -> List[str]:
    """Human-readable lines describing a round-trip result."""
    title = result.star_name or f"{result.distance_ly:.4g} ly target"
    lines = [
        f"{title}: twin-paradox round trip ({result.distance_ly:.4g} ly)",
        "",
    ]

    def emit_leg(leg: LegResult) -> None:
        lines.append(f"  {leg.name:8}  {_profile_label(leg.profile)}")
        lines.append(f"    ship time              : {leg.proper_time_years:.3f} years")
        lines.append(f"    Earth time             : {leg.earth_time_years:.3f} years")
        lines.append(
            f"    Doppler factor         : {leg.doppler_factor:.4f}  ({_doppler_note(leg.doppler_factor)})"
        )
        lines.append(
            f"    Earth broadcasts heard : {leg.broadcasts_received_years:.3f} years"
        )
        if leg.peak_beta is not None:
            lines.append(
                f"    peak speed             : {leg.peak_beta:.4f} c  (gamma {leg.peak_gamma:.3f})"
            )

    emit_leg(result.outbound)
    if result.stay.earth_time_years > 0:
        emit_leg(result.stay)
    emit_leg(result.inbound)
    lines.extend(
        [
            "",
            "  totals",
            f"    ship time              : {result.proper_time_years:.3f} years",
            f"    Earth time             : {result.earth_time_years:.3f} years",
            f"    age gap                : {result.age_gap_years:.3f} years (traveller younger)",
            f"    broadcasts heard       : {result.broadcasts_received_years:.3f} Earth years",
            f"    departure year         : {result.departure_year:.0f}",
            f"    return year            : {result.return_year:.2f}",
        ]
    )
    return lines


def format_roundtrip(result: RoundTripResult) -> str:
    """Return the formatted round-trip report."""
    return "\n".join(roundtrip_lines(result))


__all__ = [
    "LegProfile",
    "LegResult",
    "RoundTripResult",
    "coast_profile",
    "rocket_profile",
    "as_profile",
    "roundtrip",
    "roundtrip_for_distance",
    "roundtrip_lines",
    "format_roundtrip",
]
