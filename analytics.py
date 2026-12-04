from functools import reduce

def filter_by_sensitivity(profiles: dict, minimum: float, maximum: float) -> dict:
    return dict(filter(
        lambda item: minimum <= float(item[1].get("sensitivity", 2.0)) <= maximum,
        profiles.items(),
    ))


def transform_profile_rows(profiles: dict) -> list[dict]:
    rows = map(
        lambda item: {
            "name": item[0].strip(),
            "sensitivity": round(float(item[1].get("sensitivity", 2.0)), 3),
            "bind_count": len(item[1].get("binds", {})),
            "extra_count": len(item[1].get("extras", [])),
            "bind_keys": sorted(item[1].get("binds", {}), key=str.casefold),
        },
        profiles.items(),
    )
    return sorted(rows, key=lambda row: row["name"].casefold())


def aggregate_profiles(profiles: dict) -> dict:
    totals = reduce(
        lambda result, profile: {
            "profiles": result["profiles"] + 1,
            "binds": result["binds"] + len(profile.get("binds", {})),
            "extras": result["extras"] + len(profile.get("extras", [])),
            "sensitivity_sum": result["sensitivity_sum"] + float(profile.get("sensitivity", 2.0)),
        },
        profiles.values(),
        {"profiles": 0, "binds": 0, "extras": 0, "sensitivity_sum": 0.0},
    )
    count = totals["profiles"]
    totals["average_sensitivity"] = totals["sensitivity_sum"] / count if count else 0.0
    del totals["sensitivity_sum"]
    return totals


def transformed_commands(profiles: dict) -> list[tuple[str, str, str]]:
    commands = []
    for profile_name, profile in profiles.items():
        binds = map(
            lambda item: (profile_name, f"bind {item[0]}", item[1].strip()),
            profile.get("binds", {}).items(),
        )
        extras = map(
            lambda command: (profile_name, "extra", command.strip()),
            profile.get("extras", []),
        )
        commands.extend(binds)
        commands.extend(extras)

    return sorted(commands, key=lambda row: (row[0].casefold(), row[1].casefold(), row[2].casefold()))
