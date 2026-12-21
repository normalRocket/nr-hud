# -*- coding: utf-8 -*-
"""演示数据：没有开游戏时预览 HUD 用（字段形状和 MessageToDict 输出一致）。"""
from __future__ import annotations

import time


def make_demo(scenario: str = "scm", t: float | None = None) -> dict:
    if t is None:
        t = time.time()
    import math
    wob = math.sin(t * 0.7)
    wob2 = math.sin(t * 0.31 + 1.0)
    seq = int((t * 20) % 1000000)

    sc = scenario
    if sc == "nav":
        mode = "VEHICLE_MASTER_MODE_NAVIGATION"
        qstate = "QUANTUM_TRAVEL_STATE_TRAVELING"
        qextra = {
            "state": qstate,
            "spool_ratio": 1.0,
            "calibration_ratio": 1.0,
            "destination": {"id": "Stanton2c", "display_name": "耶拉 (Yela)"},
            "eta_seconds": max(1.0, 120.0 * (1.0 - ((t % 120.0) / 120.0))),
            "remaining_distance_m": max(1.0, 3.0e9 * (1.0 - ((t % 120.0) / 120.0))),
        }
        speed = 310 + 8 * wob
        alt = 15848 + 50 * wob2
        density = 0.42
        gear = {"gear": "VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTED"}
        heading = (103 + 3 * wob2) % 360
    elif sc == "space":
        mode = "VEHICLE_MASTER_MODE_SCM"
        qstate = "QUANTUM_TRAVEL_STATE_IDLE"
        qextra = {"state": qstate}
        speed = 236 + 12 * wob
        alt = None
        density = None
        gear = {"gear": "VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTED"}
        heading = (103 + 2 * wob) % 360
    else:  # scm in atmosphere
        mode = "VEHICLE_MASTER_MODE_SCM"
        qstate = "QUANTUM_TRAVEL_STATE_IDLE"
        qextra = {"state": qstate}
        speed = 236 + 14 * wob
        alt = 15848 + 40 * wob2
        density = 0.42 + 0.02 * wob
        gear = {"gear": "VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTED"}
        heading = (103 + 2 * wob) % 360

    instruments = {
        "speed": speed,
        "hydrogen_fuel": 0.965,
        "quantum_fuel": 0.78,
        "g_meter": {"current": 1.2 + 0.3 * wob, "max": 4.8},
        "boost": {"engaged": sc == "scm", "output": 0.62 if sc == "scm" else 0.0,
                  "reserves": 0.78 + 0.12 * wob2 if sc != "space" else 0.42, "critical": sc == "space"},
        "radar_altitude": (alt - 20.0) if alt is not None else 3.4028234663852886e38,
        "vertical_speed_indicator": 12.0 + 4 * wob if alt is not None else 0.0,
        "atmospheric_density": density if density is not None else 0.0,
        "heading": heading,
    }
    if alt is not None:
        instruments["altitude"] = alt

    settings = {
        "ifcs_coupled": {"enabled": True, "active": True},
        "ifcs_esp": {"enabled": True, "active": True},
        "ifcs_gravity_compensation": {"enabled": True, "active": True},
        "ifcs_g_safe": {"enabled": True, "active": True},
        "ifcs_cruise_mode": {"enabled": True, "active": False},
        "ifcs_spacebreak_enables_boost": True,
        "ifcs_speed_limiter": {"enabled": True, "active": False},
        "ifcs_proximity_assist": {"enabled": True, "active": True},
        "ifcs_proximity_assist_landing": {"enabled": True, "active": False},
        "ifcs_stability": {"enabled": True, "active": True},
        "ifcs_core": {"enabled": True, "active": True},
        "ifcs_g_safe_disabled_by_boost": True,
        "ifcs_command_behaviour": {"enabled": True, "active": True},
    }

    vehicle_state = {
        "name": "001 - 铁砧 箭矢\nAnvil Arrow",
        "class_name": "ANVL_Arrow",
        "manufacturer": "铁砧航天",
        "type": "VEHICLE_TYPE_SPACESHIP",
        "lights_enabled": True,
        "doors": {"open_state": "DOOR_OPEN_STATE_CLOSED", "lock_state": "DOOR_LOCK_STATE_LOCKED"},
        "annunciators": {
            "pwr": "ANNUNCIATOR_STATE_NOMINAL",
            "wpn": "ANNUNCIATOR_STATE_MINOR_ON" if sc == "scm" else "ANNUNCIATOR_STATE_NOMINAL",
            "thr": "ANNUNCIATOR_STATE_NOMINAL",
            "shld": "ANNUNCIATOR_STATE_NOMINAL",
            "cool": "ANNUNCIATOR_STATE_OFF" if sc == "scm" else "ANNUNCIATOR_STATE_NOMINAL",
            "qdrv": "ANNUNCIATOR_STATE_NOMINAL",
            "radr": "ANNUNCIATOR_STATE_NOMINAL",
            "prox": "ANNUNCIATOR_STATE_MAJOR_ON" if sc == "space" else "ANNUNCIATOR_STATE_NOMINAL",
            "hit": "ANNUNCIATOR_STATE_NOMINAL",
            "misl": "ANNUNCIATOR_STATE_NOMINAL",
        },
        "flight": {
            "state": gear,
            "settings": settings,
            "instruments": instruments,
        },
        "power": {
            "powerplants": True, "engines": True, "weapons": True, "coolers": True,
            "life_support": True, "sensors": True, "shield_generators": True, "shield_emitters": True,
        },
        "shields": {"level": 0.86 if sc != "space" else 0.42, "faces": [0.86 if sc != "space" else 0.42]},
        "health": 1.0,
        "master_mode": {"mode": mode, "spooled": True},
        "quantum_travel": qextra,
    }
    if sc == "scm":
        vehicle_state["shields"] = {"level": 0.86, "faces": [0.86, 0.86, 0.86, 0.86]}
    return {
        "header": {"sequence": str(seq), "game_time_unix_ms": str(int(t * 1000))},
        "game": {
            "state": "GAME_STATE_IN_GAME", "game_mode": "SC_Default",
            "debug": {"fps": 58.0, "frame_time_ms": 17.2, "ping_ms": 30.0},
        },
        "actor": {
            "vitals": {
                "health": {"current": 100.0, "max": 100.0}, "oxygen": {"current": 1.0, "max": 1.0},
                "hunger": {"current": 95.0, "max": 100.0}, "thirst": {"current": 90.0, "max": 100.0},
                "body_temperature": {"current": 36.5, "max": 100.0}, "heart_rate": 61.0,
                "gravity": 1.0, "pressure": 1.0,
            },
            "state": {
                "locomotion": "ACTOR_LOCOMOTION_STATE_SEATED", "crew_role": "ACTOR_CREW_ROLE_PILOT",
                "seat_name": "ANVL_Arrow_Seat_Pilot", "uec_balance": "1418234",
                "operator_mode": "ACTOR_OPERATOR_MODE_FLIGHT",
                "location": {"hierarchy": [
                    {"id": "StantonSolarSystem", "display_name": "斯坦顿星系"},
                    {"id": "StantonStar", "display_name": "斯坦顿 (Stanton)"},
                    {"id": "Stanton2", "display_name": "十字军 (Crusader)"},
                    {"id": "Stanton2c", "display_name": "耶拉 (Yela)"}],
                    "jurisdiction": {"id": "CrusaderIndustries", "display_name": "十字军工业"}},
        "crime_stat": 0, "player_name": "TestPilot",
            },
            "environment": {"external_temperature": 21.0, "breathable_atmosphere": True},
        },
        "weapons": {
            "preset_index": 0, "preset_name": "All Weapons",
            "settings": {"precision_lines": True, "use_single_pips": True, "gimbals_locked": True},
            "weapons": [
                {"name": "BEHR_LaserCannon_S3_01", "is_powered": True, "ready_to_fire": True, "contained_in_preset": True},
                {"name": "BEHR_LaserCannon_S1_02", "is_powered": True, "ready_to_fire": True, "contained_in_preset": True},
                {"name": "BEHR_LaserCannon_S1_03", "is_powered": True, "ready_to_fire": True, "contained_in_preset": True},
                {"name": "BEHR_LaserCannon_S3_04", "is_powered": True, "ready_to_fire": True, "contained_in_preset": True},
            ],
            "countermeasures": [
                {"type": "COUNTERMEASURE_TYPE_DECOY", "amount": 48},
                {"type": "COUNTERMEASURE_TYPE_NOISE", "amount": 5},
            ],
        },
        "vehicle": {"state": vehicle_state},
    }
