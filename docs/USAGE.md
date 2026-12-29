# Usage

Install in a virtual environment:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

## Command line

```bash
stellar-relativity list                                 # every star, by distance
stellar-relativity report "Proxima Centauri" --speed 0.9
stellar-relativity table --speed 0.5                    # compare all stars
stellar-relativity rocket "Sirius A" --g 1.0            # 1 g flip-and-burn trip
stellar-relativity roundtrip "Proxima Centauri" --speed 0.9 --stay 2
stellar-relativity roundtrip "Proxima Centauri" --g 1   # 1 g there and back
stellar-relativity map                                  # ASCII sky map
stellar-relativity export --speed 0.9 > catalog.json    # machine-readable
```

## Twin-paradox round trip

Fly to a catalog star and back. Each leg coasts at a fixed `--speed` or
flip-and-burns at `--g`; `--stay` is optional rest time at the star. The
report gives ship and Earth time per leg and in total, the age gap at
reunion, the return year, the Doppler factor of Earth's signals on each
leg, and how many Earth years of broadcasts the traveller receives.

```bash
stellar-relativity roundtrip "Proxima Centauri" --speed 0.9 --stay 2
stellar-relativity roundtrip "Sirius A" --g 1 --year 2026
```

Outbound and inbound profiles can differ:

```bash
stellar-relativity roundtrip "Tau Ceti" --outbound-speed 0.8 --inbound-g 1
```

## Python API

```python
from stellar_relativity.catalog import find
from stellar_relativity.travel import travel_times
from stellar_relativity.relativistic_rocket import flip_and_burn
from stellar_relativity.energy import kinetic_energy_in_mc2
from stellar_relativity.roundtrip import roundtrip, rocket_profile

star = find("Tau Ceti")

cruise = travel_times(star.distance_ly, 0.9)     # constant velocity
print(cruise.proper_time_years, "yr onboard")

rocket = flip_and_burn(star.distance_ly, 1.0)    # realistic 1 g accel
print(rocket.ship_time_years, "yr ship,", rocket.earth_time_years, "yr Earth")

print(kinetic_energy_in_mc2(0.9), "x the ship's rest energy to reach 0.9c")

trip = roundtrip("Proxima Centauri", outbound=0.9, stay_years=2)
print(trip.age_gap_years, "yr age gap; returns in", trip.return_year)
print(trip.outbound.doppler_factor, "outbound Doppler,", trip.inbound.broadcasts_received_years, "yr of inbound broadcasts")

home = roundtrip("Sirius A", outbound=rocket_profile(1.0))
print(home.proper_time_years, "yr ship for a 1 g round trip")
```

See [`docs/PHYSICS.md`](PHYSICS.md) for the equations behind each module.
