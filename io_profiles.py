from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path
from typing import Any


CSV_COLUMNS = ("profile_name", "sensitivity", "binds", "extras")
PROFILE_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_]{1,24}$")
COMMAND_RE = re.compile(r'^[A-Za-z0-9_+\-./ *"=;,]+$')


def _validate_profile(name: Any, profile: Any, location: str) -> tuple[dict | None, list[str]]:
    errors = []
    if not isinstance(name, str) or not PROFILE_RE.fullmatch(name):
        return None, [f"{location}: некорректное имя профиля {name!r}."]
    if not isinstance(profile, dict):
        return None, [f"{location} ({name}): профиль должен быть объектом."]

    sensitivity = profile.get("sensitivity")
    if isinstance(sensitivity, bool) or not isinstance(sensitivity, (int, float)):
        errors.append(f"{location} ({name}): sensitivity должна быть числом от 0.1 до 10.0.")
        sensitivity_value = None
    else:
        sensitivity_value = float(sensitivity)
        if not math.isfinite(sensitivity_value) or not 0.1 <= sensitivity_value <= 10.0:
            errors.append(f"{location} ({name}): sensitivity должна быть числом от 0.1 до 10.0.")

    binds = profile.get("binds")
    clean_binds = {}
    if not isinstance(binds, dict):
        errors.append(f"{location} ({name}): binds должны быть объектом ключ-команда.")
    else:
        for key, command in binds.items():
            if not isinstance(key, str) or not KEY_RE.fullmatch(key):
                errors.append(f"{location} ({name}): некорректная клавиша {key!r}.")
                continue
            if not _valid_command(command):
                errors.append(f"{location} ({name}), клавиша {key}: некорректная команда.")
                continue
            clean_binds[key] = command.strip()

    extras = profile.get("extras")
    clean_extras = []
    if not isinstance(extras, list):
        errors.append(f"{location} ({name}): extras должны быть списком команд.")
    else:
        for index, command in enumerate(extras, start=1):
            if not _valid_command(command):
                errors.append(f"{location} ({name}), команда {index}: некорректная команда.")
                continue
            clean_extras.append(command.strip())

    if errors:
        return None, errors
    return {"sensitivity": sensitivity_value, "binds": clean_binds, "extras": clean_extras}, []


def _valid_command(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and "\n" not in value
        and "\r" not in value
        and COMMAND_RE.fullmatch(value.strip()) is not None
        and value.count('"') % 2 == 0
    )


def _normalized_profiles(profiles: dict) -> dict:
    if not isinstance(profiles, dict):
        raise ValueError("profiles должен быть словарём профилей.")
    normalized, all_errors = {}, []
    for name, profile in profiles.items():
        clean, errors = _validate_profile(name, profile, "Экспорт")
        all_errors.extend(errors)
        if clean is not None:
            normalized[name] = clean
    if all_errors:
        raise ValueError("\n".join(all_errors))
    return normalized


def export_json(profiles: dict, path: str | Path) -> None:
    normalized = _normalized_profiles(profiles)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def import_json(path: str | Path) -> tuple[dict, list[str]]:
    source = Path(path)
    try:
        data = json.loads(source.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}, [f"Файл не найден: {source}"]
    except (OSError, UnicodeError) as exc:
        return {}, [f"Не удалось прочитать {source}: {exc}"]
    except json.JSONDecodeError as exc:
        return {}, [f"Некорректный JSON, строка {exc.lineno}, столбец {exc.colno}: {exc.msg}"]

    if not isinstance(data, dict):
        return {}, ["В корне JSON должен быть объект профилей."]
    profiles = {}
    errors = []
    for name, profile in data.items():
        clean, record_errors = _validate_profile(name, profile, "JSON")
        errors.extend(record_errors)
        if clean is not None:
            profiles[name] = clean
    if not data:
        errors.append("JSON не содержит профилей.")
    return profiles, errors


def export_csv(profiles: dict, path: str | Path) -> None:
    normalized = _normalized_profiles(profiles)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for name, profile in normalized.items():
            writer.writerow({
                "profile_name": name,
                "sensitivity": profile["sensitivity"],
                "binds": json.dumps(profile["binds"], ensure_ascii=False),
                "extras": json.dumps(profile["extras"], ensure_ascii=False),
            })


def import_csv(path: str | Path) -> tuple[dict, list[str]]:
    source = Path(path)
    try:
        stream = source.open("r", encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        return {}, [f"Файл не найден: {source}"]
    except OSError as exc:
        return {}, [f"Не удалось открыть {source}: {exc}"]

    profiles = {}
    errors = []
    with stream:
        try:
            reader = csv.DictReader(stream)
            if reader.fieldnames is None:
                return {}, ["CSV пуст или в нём отсутствует строка заголовков."]
            missing_columns = [column for column in CSV_COLUMNS if column not in reader.fieldnames]
            if missing_columns:
                return {}, [f"В CSV отсутствуют колонки: {', '.join(missing_columns)}."]
            for row in reader:
                line = reader.line_num
                name = row.get("profile_name")
                if None in row:
                    errors.append(f"CSV, строка {line}: лишние значения после последней колонки.")
                    continue
                if not name or name in profiles:
                    errors.append(f"CSV, строка {line}: пустое или повторяющееся имя профиля {name!r}.")
                    continue
                try:
                    binds = json.loads(row["binds"])
                    extras = json.loads(row["extras"])
                    sensitivity = float(row["sensitivity"])
                except (json.JSONDecodeError, TypeError, ValueError) as exc:
                    errors.append(f"CSV, строка {line} ({name}): ошибка формата данных: {exc}.")
                    continue
                clean, record_errors = _validate_profile(
                    name,
                    {"sensitivity": sensitivity, "binds": binds, "extras": extras},
                    f"CSV, строка {line}",
                )
                errors.extend(record_errors)
                if clean is not None:
                    profiles[name] = clean
        except (csv.Error, UnicodeError) as exc:
            errors.append(f"Ошибка чтения CSV: {exc}")
    if not profiles and not errors:
        errors.append("CSV не содержит профилей.")
    return profiles, errors

