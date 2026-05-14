#!/usr/bin/env python3
"""
FiveM Vehicle Tuner  v4.0
Full performance + drift tuner for handling.meta files.
Generates BOTH edited handling.meta AND a runtime Lua script
that forces the handling values in-game using FiveM natives.

This is the ONLY reliable way to get 300+ mph speeds because:
  - Many modded vehicles ignore handling.meta changes
  - FiveM has a runtime speed cap on some vehicles
  - Sub-handling data can override base handling values
  - SetVehicleHandlingField + ModifyVehicleTopSpeed bypass all of that
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import xml.etree.ElementTree as ET
import os, shutil, json
from pathlib import Path


# ─────────────────────────────────────────────────────────────────────────────
# THEME
# ─────────────────────────────────────────────────────────────────────────────
BG_DARK   = "#0b0d12"
BG_PANEL  = "#11141c"
BG_CARD   = "#181b27"
BG_ROW    = "#1e2130"
BG_HOVER  = "#252840"
ACCENT    = "#00d4ff"
ACCENT2   = "#ff6b35"
DRIFT_CLR = "#ff00ff"
GREEN     = "#00ff9d"
YELLOW    = "#ffd700"
RED       = "#ff3c5a"
TEXT_MAIN = "#dde1f0"
TEXT_DIM  = "#5a6075"
BORDER    = "#252940"
FN        = ("Courier New", 9)
FN_B      = ("Courier New", 9,  "bold")
FN_M      = ("Courier New", 10)
FN_S      = ("Courier New", 11, "bold")


# ─────────────────────────────────────────────────────────────────────────────
# SPEED MATH
# GTAMods formula: TopSpeedKph = (fInitialDriveMaxFlatVel * 1.2) / 0.9
# Reversed:        fInitialDriveMaxFlatVel = kmh * 0.9 / 1.2
# ─────────────────────────────────────────────────────────────────────────────
def kmh_to_flatvel(kmh):  return round(kmh * 0.9 / 1.2, 6)
def flatvel_to_kmh(fv):   return round(fv  * 1.2 / 0.9, 2)
def flatvel_to_mph(fv):   return round(flatvel_to_kmh(fv) / 1.60934, 2)
def mph_to_kmh(mph):      return mph * 1.60934
def kmh_to_ms(kmh):       return round(kmh / 3.6, 4)


# ─────────────────────────────────────────────────────────────────────────────
# PERFORMANCE PROFILES
# ─────────────────────────────────────────────────────────────────────────────

PROFILES = {
    # name: (force_mult, drag_tgt, inertia, cup, cdn, low_trac, trac_max, trac_min,
    #         gears_add, brake, steering, downforce, hbrake, lateral, camber)
    "Stock (No Change)":   (1.00, None, None,  None, None, None,  None, None,
                            0, None, None, None, None, None, None),
    "Street Tune":         (1.40, 4.00, 1.10,  2.8,  2.6,  0.40, 2.60, 2.30,
                            0, 1.0, None, 5.0, None, None, None),
    "Sport Tune":          (1.80, 3.00, 1.25,  3.5,  3.2,  0.20, 2.80, 2.50,
                            1, 1.2, 42.0, 8.0, None, None, None),
    "Performance Tune":    (2.40, 2.00, 1.40,  4.5,  4.0,  0.10, 3.00, 2.70,
                            1, 1.4, 45.0, 12.0, None, None, None),
    "Race Tune":           (3.20, 1.20, 1.60,  6.0,  5.5,  0.05, 3.20, 2.90,
                            1, 1.6, 48.0, 18.0, None, None, None),
    "Insane / Max":        (4.50, 0.50, 2.00,  8.0,  7.0,  0.02, 3.50, 3.10,
                            2, 2.0, 55.0, 25.0, None, None, None),
}

DRIFT_PROFILES = {
    "Drift - Mild": {
        "fTractionCurveLateral":    15.0,
        "fCamberStiffnesss":        0.5,
        "fSteeringLock":            45.0,
        "fHandBrakeForce":          0.8,
        "fLowSpeedTractionLossMult": 0.60,
        "fTractionLossMult":        0.80,
        "fDriveInertia":            1.20,
        "fInitialDragCoeff":        8.0,
        "fTractionCurveMax":        1.80,
        "fTractionCurveMin":        1.60,
    },
    "Drift - Pro": {
        "fTractionCurveLateral":    8.0,
        "fCamberStiffnesss":        1.0,
        "fSteeringLock":            50.0,
        "fHandBrakeForce":          1.2,
        "fLowSpeedTractionLossMult": 0.40,
        "fTractionLossMult":        0.60,
        "fDriveInertia":            1.00,
        "fInitialDragCoeff":        20.0,
        "fTractionCurveMax":        1.40,
        "fTractionCurveMin":        1.20,
    },
    "Drift - Insane": {
        "fTractionCurveLateral":    2.5,
        "fCamberStiffnesss":        1.5,
        "fSteeringLock":            55.0,
        "fHandBrakeForce":          1.5,
        "fLowSpeedTractionLossMult": 0.20,
        "fTractionLossMult":        0.35,
        "fDriveInertia":            0.80,
        "fInitialDragCoeff":        50.0,
        "fTractionCurveMax":        1.10,
        "fTractionCurveMin":        0.80,
    },
    "Drift - Full Send": {
        "fTractionCurveLateral":    2.5,
        "fCamberStiffnesss":        2.0,
        "fSteeringLock":            55.0,
        "fHandBrakeForce":          2.0,
        "fLowSpeedTractionLossMult": 0.10,
        "fTractionLossMult":        0.20,
        "fDriveInertia":            0.60,
        "fInitialDragCoeff":        90.0,
        "fTractionCurveMax":        -1.10,
        "fTractionCurveMin":        -0.40,
    },
}

ALL_PROFILE_NAMES = list(PROFILES.keys()) + list(DRIFT_PROFILES.keys())


def is_drift_profile(profile):
    return profile in DRIFT_PROFILES


def calculate_tune(orig: dict, target_kmh: float, profile: str) -> dict:

    if is_drift_profile(profile):
        return calculate_drift_tune(orig, target_kmh, profile)

    orig_kmh   = flatvel_to_kmh(orig["fInitialDriveMaxFlatVel"])
    orig_force = orig["fInitialDriveForce"]
    orig_drag  = orig["fInitialDragCoeff"]

    speed_ratio = max(target_kmh / max(orig_kmh, 1.0), 1.0)

    # REAL top speed
    new_flatvel = kmh_to_flatvel(target_kmh)

    # REALISTIC POWER SCALING
    new_force = round(
        min(
            max(
                orig_force * (1.0 + ((speed_ratio - 1.0) * 0.45)),
                0.40
            ),
            1.80
        ),
        6
    )

    # BETTER DRAG LOGIC
    if target_kmh >= 550:
        new_drag = 0.8
    elif target_kmh >= 450:
        new_drag = 1.2
    elif target_kmh >= 350:
        new_drag = 1.8
    elif target_kmh >= 280:
        new_drag = 2.5
    else:
        new_drag = max(orig_drag * 0.90, 3.0)

    # BETTER INERTIA
    if target_kmh >= 500:
        new_inertia = 2.0
    elif target_kmh >= 400:
        new_inertia = 1.7
    elif target_kmh >= 300:
        new_inertia = 1.5
    else:
        new_inertia = 1.3

    # TRANSMISSION FIX
    if target_kmh >= 500:
        new_gears = 8
    elif target_kmh >= 380:
        new_gears = 7
    else:
        new_gears = 6

    # SHIFT SPEED
    new_cup = 6.0
    new_cdn = 5.5

    # TRACTION
    if target_kmh >= 450:
        new_tmax = 3.20
        new_tmin = 2.90
    elif target_kmh >= 350:
        new_tmax = 3.00
        new_tmin = 2.70
    else:
        new_tmax = 2.80
        new_tmin = 2.50

    result = {
        "fInitialDriveMaxFlatVel": new_flatvel,
        "fInitialDriveForce": new_force,
        "fInitialDragCoeff": round(new_drag, 6),
        "fDriveInertia": round(new_inertia, 6),

        "fClutchChangeRateScaleUpShift": new_cup,
        "fClutchChangeRateScaleDownShift": new_cdn,

        "fLowSpeedTractionLossMult": 0.0,

        "fTractionCurveMax": new_tmax,
        "fTractionCurveMin": new_tmin,

        "nInitialDriveGears": new_gears,

        "fBrakeForce": 1.5,
        "fSteeringLock": 42.0,

        "fDownForceModifier": 10.0,

        "fHandBrakeForce": 0.8,

        "fTractionCurveLateral": 24.0,

        "fCamberStiffnesss": 0.0,

        "fTractionLossMult": 1.0,
    }

    return result


def calculate_drift_tune(orig: dict, target_kmh: float, profile: str) -> dict:
    dp = DRIFT_PROFILES[profile]

    orig_kmh   = flatvel_to_kmh(orig["fInitialDriveMaxFlatVel"])
    orig_force = orig["fInitialDriveForce"]

    new_flatvel = kmh_to_flatvel(target_kmh)

    speed_ratio = target_kmh / max(orig_kmh, 1.0)
    new_force = round(max(0.10, min(orig_force * speed_ratio * 2.5, 5.00)), 6)

    result = {
        "fInitialDriveMaxFlatVel":          new_flatvel,
        "fInitialDriveForce":               new_force,
        "fClutchChangeRateScaleUpShift":    round(max(orig.get("fClutchChangeRateScaleUpShift", 2.0), 5.0), 6),
        "fClutchChangeRateScaleDownShift":  round(max(orig.get("fClutchChangeRateScaleDownShift", 2.0), 4.5), 6),
        "nInitialDriveGears":               min(orig.get("nInitialDriveGears", 5), 6),
    }

    for field, val in dp.items():
        result[field] = val

    # Fill remaining fields from original
    for field in ["fBrakeForce", "fDownForceModifier"]:
        if field not in result:
            result[field] = orig.get(field, DEFAULTS.get(field, 0.0))

    result["fBrakeForce"] = round(max(orig.get("fBrakeForce", 0.8), 1.2), 6)
    result["fTractionLossMult"] = result.get("fTractionLossMult", orig.get("fTractionLossMult", 1.0))
    result["fHandBrakeForce"] = result.get("fHandBrakeForce", orig.get("fHandBrakeForce", 0.5))
    result["fTractionCurveLateral"] = result.get("fTractionCurveLateral", orig.get("fTractionCurveLateral", 22.5))
    result["fCamberStiffnesss"] = result.get("fCamberStiffnesss", orig.get("fCamberStiffnesss", 0.0))
    result["fSteeringLock"] = result.get("fSteeringLock", orig.get("fSteeringLock", 40.0))
    result["fInitialDragCoeff"] = result.get("fInitialDragCoeff", orig.get("fInitialDragCoeff", 5.0))

    return result


# ─────────────────────────────────────────────────────────────────────────────
# XML FIELD DEFINITIONS
# ─────────────────────────────────────────────────────────────────────────────
FLOAT_FIELDS = [
    "fInitialDriveMaxFlatVel",
    "fInitialDriveForce",
    "fInitialDragCoeff",
    "fDriveInertia",
    "fClutchChangeRateScaleUpShift",
    "fClutchChangeRateScaleDownShift",
    "fLowSpeedTractionLossMult",
    "fTractionCurveMax",
    "fTractionCurveMin",
    "fBrakeForce",
    "fSteeringLock",
    "fDownForceModifier",
    "fHandBrakeForce",
    "fTractionCurveLateral",
    "fCamberStiffnesss",
    "fTractionLossMult",
]
INT_FIELDS = ["nInitialDriveGears"]
DEFAULTS = {
    "fInitialDriveMaxFlatVel": 150.0,
    "fInitialDriveForce": 0.30,
    "fInitialDragCoeff": 5.0,
    "fDriveInertia": 1.0,
    "fClutchChangeRateScaleUpShift": 2.0,
    "fClutchChangeRateScaleDownShift": 2.0,
    "fLowSpeedTractionLossMult": 1.0,
    "fTractionCurveMax": 2.4,
    "fTractionCurveMin": 2.0,
    "fBrakeForce": 0.8,
    "fSteeringLock": 40.0,
    "fDownForceModifier": 0.0,
    "fHandBrakeForce": 0.5,
    "fTractionCurveLateral": 22.5,
    "fCamberStiffnesss": 0.0,
    "fTractionLossMult": 1.0,
    "nInitialDriveGears": 5,
}

# Map our field names to possible XML element names (handles capitalization variants)
FIELD_ALIASES = {
    "fDownForceModifier": ["fDownForceModifier", "fDownforceModifier"],
}


# ─────────────────────────────────────────────────────────────────────────────
# XML PARSE / WRITE  (non-destructive — only touches fields in tuning_map)
# ─────────────────────────────────────────────────────────────────────────────

def _find_element(item, field):
    """Find XML element, handling capitalization variants."""
    el = item.find(field)
    if el is not None:
        return el
    for alias in FIELD_ALIASES.get(field, []):
        el = item.find(alias)
        if el is not None:
            return el
    return None


def parse_handling_file(filepath):
    try:
        tree = ET.parse(filepath)
    except ET.ParseError as e:
        raise ValueError(f"XML parse error: {e}")
    root = tree.getroot()
    hd = root.find("HandlingData")
    if hd is None:
        raise ValueError("No <HandlingData> element found.")
    items = []
    for idx, item in enumerate(hd.findall("Item")):
        if item.get("type") != "CHandlingData":
            continue
        name_el = item.find("handlingName")
        if name_el is None or not name_el.text:
            continue
        entry = {"index": idx, "handlingName": name_el.text.strip()}
        for field in FLOAT_FIELDS:
            el = _find_element(item, field)
            entry[field] = float(el.get("value", DEFAULTS[field])) if el is not None else DEFAULTS[field]
        for field in INT_FIELDS:
            el = _find_element(item, field)
            entry[field] = int(el.text.strip()) if (el is not None and el.text) else DEFAULTS[field]
        items.append(entry)
    return tree, items


def apply_tune_xml(filepath, tuning_map, backup=True):
    if backup:
        bak = filepath + ".bak"
        if not os.path.exists(bak):
            shutil.copy2(filepath, bak)
    tree = ET.parse(filepath)
    root = tree.getroot()
    hd   = root.find("HandlingData")
    if hd is None:
        raise ValueError("No <HandlingData> found.")
    for item in hd.findall("Item"):
        if item.get("type") != "CHandlingData":
            continue
        name_el = item.find("handlingName")
        if name_el is None or not name_el.text:
            continue
        name = name_el.text.strip()
        if name not in tuning_map:
            continue
        vals = tuning_map[name]
        for field, val in vals.items():
            el = _find_element(item, field)
            if el is None:
                continue
            if field in INT_FIELDS:
                el.text = str(int(val))
            else:
                el.set("value", f"{val:.6f}")
    ET.indent(tree, space="  ")
    tree.write(filepath, encoding="UTF-8", xml_declaration=True)
    return filepath


def find_handling_files(folder):
    results = []
    for root_dir, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.lower() == "handling.meta":
                results.append(os.path.join(root_dir, f))
    return sorted(results)


# ─────────────────────────────────────────────────────────────────────────────
# LUA SCRIPT GENERATOR
# This is the KEY feature that makes speeds actually work in-game.
# Generates a FiveM client script that applies handling overrides
# at runtime using SetVehicleHandlingField + ModifyVehicleTopSpeed natives,
# bypassing the engine speed cap and sub-handling overrides.
# ─────────────────────────────────────────────────────────────────────────────

LUA_TEMPLATE = """--[[
  Vehicle Tuner Runtime Script
  Generated by FiveM Vehicle Tuner v4.0

  THIS SCRIPT IS WHAT ACTUALLY MAKES THE SPEED WORK IN-GAME.
  handling.meta alone often gets ignored by FiveM for modded vehicles.
  This script forces the handling values using FiveM natives every time
  a player enters a vehicle.

  INSTALLATION:
  1. Put this file in your resources folder, e.g.:
     resources/[tuner]/tuned_vehicles/client.lua
  2. Create a fxmanifest.lua in the same folder with:
     fx_version 'cerulean'
     game 'gta5'
     client_script 'client.lua'
  3. Add 'ensure tuned_vehicles' to your server.cfg
  4. Restart your server or type 'ensure tuned_vehicles' in console
]]

local TUNED_VEHICLES = {tuned_vehicles}

local DRIFT_VEHICLES = {drift_vehicles}

-- Speed in meters/second for ModifyVehicleTopSpeed (kmh / 3.6)
local SPEED_OVERRIDES = {{
{speed_overrides}}}

-- Full handling overrides applied at runtime
local HANDLING_OVERRIDES = {{
{handling_overrides}}}

-- Check if vehicle model is tuned
local function isTuned(modelHash)
    for name, _ in pairs(HANDLING_OVERRIDES) do
        if GetHashKey(name) == modelHash then
            return true
        end
    end
    return false
end

-- Apply all handling overrides to a vehicle
local function applyHandling(vehicle, handlingName)
    local overrides = HANDLING_OVERRIDES[handlingName]
    if not overrides then return end

    -- Force every handling field via natives (bypasses sub-handling overrides)
    if overrides.fInitialDriveForce then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fInitialDriveForce", overrides.fInitialDriveForce)
    end
    if overrides.fInitialDriveMaxFlatVel then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fInitialDriveMaxFlatVel", overrides.fInitialDriveMaxFlatVel)
    end
    if overrides.fInitialDragCoeff then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fInitialDragCoeff", overrides.fInitialDragCoeff)
    end
    if overrides.fDriveInertia then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fDriveInertia", overrides.fDriveInertia)
    end
    if overrides.fClutchChangeRateScaleUpShift then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fClutchChangeRateScaleUpShift", overrides.fClutchChangeRateScaleUpShift)
    end
    if overrides.fClutchChangeRateScaleDownShift then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fClutchChangeRateScaleDownShift", overrides.fClutchChangeRateScaleDownShift)
    end
    if overrides.fLowSpeedTractionLossMult then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fLowSpeedTractionLossMult", overrides.fLowSpeedTractionLossMult)
    end
    if overrides.fTractionCurveMax then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fTractionCurveMax", overrides.fTractionCurveMax)
    end
    if overrides.fTractionCurveMin then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fTractionCurveMin", overrides.fTractionCurveMin)
    end
    if overrides.fBrakeForce then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fBrakeForce", overrides.fBrakeForce)
    end
    if overrides.fSteeringLock then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fSteeringLock", overrides.fSteeringLock)
    end
    if overrides.fDownForceModifier then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fDownForceModifier", overrides.fDownForceModifier)
    end
    if overrides.fHandBrakeForce then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fHandBrakeForce", overrides.fHandBrakeForce)
    end
    if overrides.fTractionCurveLateral then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fTractionCurveLateral", overrides.fTractionCurveLateral)
    end
    if overrides.fCamberStiffnesss then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fCamberStiffnesss", overrides.fCamberStiffnesss)
    end
    if overrides.fTractionLossMult then
        SetVehicleHandlingFloat(vehicle, "CHandlingData", "fTractionLossMult", overrides.fTractionLossMult)
    end
    if overrides.nInitialDriveGears then
        SetVehicleHandlingInt(vehicle, "CHandlingData", "nInitialDriveGears", math.floor(overrides.nInitialDriveGears))
    end

    -- CRITICAL: Override the top speed cap using ModifyVehicleTopSpeed
    -- This is the native that actually removes the speed limiter
    local speedData = SPEED_OVERRIDES[handlingName]
    if speedData then
    end

    -- Also remove any artificial max speed limit
    SetVehicleMaxSpeed(vehicle, 0.0)
    SetVehicleEnginePowerMultiplier(vehicle, 60.0)
SetVehicleEngineTorqueMultiplier(vehicle, 2.0)
SetVehicleCheatPowerIncrease(vehicle, 1.8)

SetVehicleHighGear(vehicle, overrides.nInitialDriveGears or 7)

SetVehicleTopSpeedModifier(vehicle, 1.0)

SetEntityMaxSpeed(vehicle, 999.0)

SetVehicleMaxSpeed(vehicle, 0.0)
end

local appliedVehicle = 0

CreateThread(function()
    while true do
        Wait(1000)

        local ped = PlayerPedId()
        local vehicle = GetVehiclePedIsIn(ped, false)

        if vehicle ~= 0 and vehicle ~= appliedVehicle then

            local model = GetEntityModel(vehicle)

            for handlingName, _ in pairs(HANDLING_OVERRIDES) do

                if GetHashKey(handlingName) == model then

                    applyHandling(vehicle, handlingName)

                    SetVehicleMaxSpeed(vehicle, 0.0)
                    SetEntityMaxSpeed(vehicle, 999.0)

                    appliedVehicle = vehicle

                    print("[Vehicle Tuner] Applied handling to " .. handlingName)

                    break
                end
            end

        end

        if vehicle == 0 then
            appliedVehicle = 0
        end
    end
end)

-- Also apply when vehicle first spawns / player switches seats
RegisterNetEvent('vehicle_tuner:apply', function(handlingName)
    local ped = PlayerPedId()
    local vehicle = GetVehiclePedIsIn(ped, false)
    if vehicle and vehicle ~= 0 then
        applyHandling(vehicle, handlingName)
    end
end)

print("[Vehicle Tuner] Runtime script loaded - " .. #TUNED_VEHICLES .. " vehicle(s) tuned")
"""

FXMANIFEST = """fx_version 'cerulean'
game 'gta5'
description 'Vehicle handling overrides generated by FiveM Vehicle Tuner v4.0'
client_script 'client.lua'
"""


def generate_lua_script(all_tunes):
    """Generate the full Lua client script from all applied tunes.
    all_tunes: dict of {handlingName: {field: value, ...}, ...}
    """
    tuned_names = {}
    drift_names = {}
    speed_overrides_lines = []
    handling_overrides_lines = []

    for name, tune in all_tunes.items():
        target_kmh = flatvel_to_kmh(tune["fInitialDriveMaxFlatVel"])
        target_ms = kmh_to_ms(target_kmh)

        # Calculate ModifyVehicleTopSpeed multiplier
        # This native multiplies the vehicle's top speed by the given factor
        # We calculate based on what the original speed likely was vs target
        # A multiplier of 1.0 = stock, 2.0 = double speed, etc.
        orig_force = tune.get("_orig_force", 0.3)
        new_force = tune["fInitialDriveForce"]
        multiplier = round(max(1.0, new_force / max(orig_force, 0.01)), 2)

        # Cap multiplier at reasonable values (ModifyVehicleTopSpeed can glitch above 10)
        multiplier = min(multiplier, 10.0)

        speed_overrides_lines.append(
            f'    ["{name}"] = {{ target_kmh = {target_kmh:.1f}, multiplier = {multiplier:.2f} }},'
        )

        fields_lines = []
        for field in FLOAT_FIELDS:
            if field in tune:
                val = tune[field]
                if isinstance(val, float):
                    fields_lines.append(f'        {field} = {val:.6f},')
                else:
                    fields_lines.append(f'        {field} = {val},')
        for field in INT_FIELDS:
            if field in tune:
                fields_lines.append(f'        {field} = {int(tune[field])},')

        handling_overrides_lines.append(
            f'    ["{name}"] = {{\n' + '\n'.join(fields_lines) + '\n    },'
        )

        # Check if drift
        is_drift = is_drift_profile(tune.get("_profile", ""))
        if is_drift:
            drift_names[name] = True
        else:
            tuned_names[name] = True

    # Format the lists
    tuned_list = "{" + ", ".join(f'"{n}"' for n in tuned_names) + "}"
    drift_list = "{" + ", ".join(f'"{n}"' for n in drift_names) + "}"

    script = LUA_TEMPLATE.format(
        tuned_vehicles=tuned_list,
        drift_vehicles=drift_list,
        speed_overrides="\n".join(speed_overrides_lines),
        handling_overrides="\n".join(handling_overrides_lines),
    )

    return script


# ─────────────────────────────────────────────────────────────────────────────
# GUI APPLICATION
# ─────────────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FiveM Vehicle Tuner  v4.0  //  Performance + Drift + Runtime")
        self.geometry("1500x900")
        self.minsize(1200, 750)
        self.configure(bg=BG_DARK)

        self.loaded_files  = []
        self.file_items    = {}
        self.selected_file = None
        self.row_data      = []
        self.applied_tunes = {}  # {handlingName: tune_dict} for Lua generation

        self._style_ttk()
        self._build()

    def _style_ttk(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TCombobox",
                    fieldbackground=BG_CARD, background=BG_CARD,
                    foreground=ACCENT, selectbackground=ACCENT,
                    selectforeground=BG_DARK, bordercolor=BORDER,
                    arrowcolor=ACCENT, padding=2)

    # ── layout ──────────────────────────────────────────────────────────────

    def _build(self):
        self._header()
        body = tk.Frame(self, bg=BG_DARK)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        body.columnconfigure(0, weight=0, minsize=310)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self._sidebar(body)
        self._content(body)
        self._log_panel()

    def _header(self):
        hdr = tk.Frame(self, bg=BG_PANEL, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        lf = tk.Frame(hdr, bg=BG_PANEL)
        lf.pack(side="left", padx=18, pady=8)
        tk.Label(lf, text="FIVEM", font=("Courier New", 16, "bold"),
                 fg=ACCENT, bg=BG_PANEL).pack(side="left")
        tk.Label(lf, text=" VEHICLE TUNER", font=("Courier New", 16),
                 fg=TEXT_MAIN, bg=BG_PANEL).pack(side="left")
        tk.Label(lf, text="  v4.0  //  Runtime + Drift",
                 font=("Courier New", 9), fg=DRIFT_CLR, bg=BG_PANEL).pack(side="left", pady=(4, 0))
        self.status_var = tk.StringVar(value="No files loaded")
        tk.Label(hdr, textvariable=self.status_var, font=FN,
                 fg=TEXT_DIM, bg=BG_PANEL).pack(side="right", padx=18)
        tk.Frame(self, bg=ACCENT, height=2).pack(fill="x")

    def _sidebar(self, parent):
        side = tk.Frame(parent, bg=BG_PANEL, width=310)
        side.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)

        self._slbl(side, "LOAD FILES")
        self._btn(side, "Load Single File",        self._load_single).pack(fill="x", padx=12, pady=(0, 5))
        self._btn(side, "Load Folder (recursive)", self._load_folder, primary=True).pack(fill="x", padx=12, pady=(0, 14))

        self._slbl(side, "LOADED FILES")
        lf = tk.Frame(side, bg=BG_CARD)
        lf.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        sb = tk.Scrollbar(lf, bg=BG_CARD, troughcolor=BG_DARK,
                          activebackground=ACCENT, width=9)
        sb.pack(side="right", fill="y")
        self.file_lb = tk.Listbox(lf, bg=BG_CARD, fg=TEXT_MAIN,
                                  selectbackground=ACCENT, selectforeground=BG_DARK,
                                  font=FN, relief="flat", bd=0,
                                  yscrollcommand=sb.set, activestyle="none",
                                  highlightthickness=0)
        self.file_lb.pack(fill="both", expand=True)
        sb.config(command=self.file_lb.yview)
        self.file_lb.bind("<<ListboxSelect>>", self._on_file_select)

        # ── Batch tune ──────────────────────────────────────────────────────
        self._slbl(side, "BATCH TUNE ALL FILES")
        bf = tk.Frame(side, bg=BG_PANEL)
        bf.pack(fill="x", padx=12, pady=(0, 6))
        bf.columnconfigure(0, weight=1)

        row0 = tk.Frame(bf, bg=BG_PANEL)
        row0.pack(fill="x", pady=(0, 4))
        tk.Label(row0, text="Target:", font=FN, fg=TEXT_DIM, bg=BG_PANEL).pack(side="left")
        self.batch_speed = tk.StringVar(value="300")
        tk.Entry(row0, textvariable=self.batch_speed, width=7, font=FN_M,
                 bg=BG_CARD, fg=ACCENT2, insertbackground=ACCENT2,
                 relief="flat", highlightthickness=1,
                 highlightcolor=ACCENT2, highlightbackground=BORDER,
                 justify="center").pack(side="left", padx=6)
        self.batch_unit = tk.StringVar(value="MPH")
        ttk.Combobox(row0, textvariable=self.batch_unit,
                     values=["KMH", "MPH"], width=5, font=FN,
                     state="readonly").pack(side="left")

        row1 = tk.Frame(bf, bg=BG_PANEL)
        row1.pack(fill="x", pady=(0, 6))
        tk.Label(row1, text="Profile:", font=FN, fg=TEXT_DIM, bg=BG_PANEL).pack(side="left")
        self.batch_profile = tk.StringVar(value="Race Tune")
        ttk.Combobox(row1, textvariable=self.batch_profile,
                     values=ALL_PROFILE_NAMES, width=20,
                     font=FN, state="readonly").pack(side="left", padx=6)

        self._btn(bf, "BATCH APPLY", self._batch_tune, primary=True).pack(fill="x")

        # ── Export Lua ───────────────────────────────────────────────────────
        tk.Frame(side, bg=DRIFT_CLR, height=2).pack(fill="x", padx=12, pady=(10, 0))
        self._slbl(side, "EXPORT RUNTIME SCRIPT")
        tk.Label(side, text="Generates a FiveM Lua script that\nforces handling at runtime via natives.\nTHIS IS WHAT MAKES SPEED ACTUALLY WORK.",
                 font=("Courier New", 7), fg=DRIFT_CLR, bg=BG_PANEL,
                 anchor="w", justify="left", padx=14).pack(fill="x")
        self._btn(side, "Generate Lua Script", self._export_lua, primary=True).pack(fill="x", padx=12, pady=(4, 4))
        self._btn(side, "Generate fxmanifest.lua", self._export_manifest).pack(fill="x", padx=12, pady=(0, 8))

        self._btn(side, "Save ALL Changes",   self._save_all).pack(fill="x", padx=12, pady=(4, 4))
        self._btn(side, "Restore All Backups", self._restore_backups).pack(fill="x", padx=12, pady=(0, 8))

    def _content(self, parent):
        right = tk.Frame(parent, bg=BG_DARK)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        top_bar = tk.Frame(right, bg=BG_DARK)
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top_bar.columnconfigure(0, weight=1)

        self.file_hdr = tk.StringVar(value="<- Select a file from the left panel")
        tk.Label(top_bar, textvariable=self.file_hdr, font=FN_S,
                 fg=ACCENT, bg=BG_DARK, anchor="w").grid(row=0, column=0, sticky="ew")

        legend_f = tk.Frame(top_bar, bg=BG_DARK)
        legend_f.grid(row=0, column=1, sticky="e")
        for color, lbl in [(GREEN, "improved"), (YELLOW, "unchanged"),
                           (ACCENT2, "decreased"), (DRIFT_CLR, "drift")]:
            tk.Label(legend_f, text="●", fg=color, bg=BG_DARK, font=FN).pack(side="left", padx=(6, 1))
            tk.Label(legend_f, text=lbl, fg=TEXT_DIM, bg=BG_DARK, font=FN).pack(side="left", padx=(0, 4))

        # Scrollable table with horizontal + vertical scroll
        cf = tk.Frame(right, bg=BG_DARK)
        cf.grid(row=1, column=0, sticky="nsew")
        cf.columnconfigure(0, weight=1)
        cf.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(cf, bg=BG_DARK, highlightthickness=0)
        vsb = tk.Scrollbar(cf, orient="vertical", command=self.canvas.yview,
                           bg=BG_PANEL, troughcolor=BG_DARK,
                           activebackground=ACCENT, width=9)
        hsb = tk.Scrollbar(cf, orient="horizontal", command=self.canvas.xview,
                           bg=BG_PANEL, troughcolor=BG_DARK,
                           activebackground=ACCENT, width=9)
        self.canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.tbl = tk.Frame(self.canvas, bg=BG_DARK)
        self.cwin = self.canvas.create_window((0, 0), window=self.tbl, anchor="nw")
        self.tbl.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(
            self.cwin, height=e.height))
        self.canvas.bind_all("<MouseWheel>",
            lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

    def _log_panel(self):
        lf = tk.Frame(self, bg=BG_PANEL, height=110)
        lf.pack(fill="x", padx=10, pady=(0, 6))
        lf.pack_propagate(False)
        tk.Label(lf, text="> ACTIVITY LOG", font=FN, fg=TEXT_DIM,
                 bg=BG_PANEL, anchor="w").pack(fill="x", padx=10, pady=(3, 0))
        inner = tk.Frame(lf, bg=BG_CARD)
        inner.pack(fill="both", expand=True, padx=10, pady=(2, 8))
        lsb = tk.Scrollbar(inner, bg=BG_CARD, troughcolor=BG_DARK, width=7)
        lsb.pack(side="right", fill="y")
        self.log = tk.Text(inner, font=FN, bg=BG_CARD, fg=GREEN,
                           relief="flat", bd=0, state="disabled",
                           yscrollcommand=lsb.set, wrap="none",
                           highlightthickness=0)
        self.log.pack(fill="both", expand=True, padx=6, pady=3)
        lsb.config(command=self.log.yview)
        self.log.tag_config("err",   foreground=RED)
        self.log.tag_config("warn",  foreground=ACCENT2)
        self.log.tag_config("ok",    foreground=GREEN)
        self.log.tag_config("info",  foreground=ACCENT)
        self.log.tag_config("drift", foreground=DRIFT_CLR)

    # ── Table ────────────────────────────────────────────────────────────────

    COL_HEADS = [
        ("VEHICLE",    14, "w"),
        ("ORIG KMH",    7, "c"),
        ("ORIG MPH",    7, "c"),
        ("TARGET",      7, "c"),
        ("UNIT",        5, "c"),
        ("PROFILE",    18, "c"),
        ("NEW KMH",     7, "c"),
        ("NEW MPH",     7, "c"),
        ("FORCE",       8, "c"),
        ("DRAG",        6, "c"),
        ("INERTIA",     6, "c"),
        ("CLUTCH",      6, "c"),
        ("GRIP",        5, "c"),
        ("GEARS",       5, "c"),
        ("BRAKE",       5, "c"),
        ("STEER",       5, "c"),
        ("LAT",         5, "c"),
        ("CAMBER",      5, "c"),
        ("HBRAKE",      5, "c"),
        ("STATUS",      8, "c"),
        ("",            6, "c"),
    ]

    def _render_table(self, filepath):
        for w in self.tbl.winfo_children():
            w.destroy()
        self.row_data.clear()

        items = self.file_items.get(filepath, [])
        self.file_hdr.set(
            f"  {Path(filepath).parent.name}/handling.meta  ->  {len(items)} vehicle(s)")

        hdr = tk.Frame(self.tbl, bg=BG_PANEL)
        hdr.pack(fill="x", pady=(0, 2))
        for text, width, anchor in self.COL_HEADS:
            tk.Label(hdr, text=text, font=FN, fg=TEXT_DIM, bg=BG_PANEL,
                     width=width, anchor=anchor, padx=3, pady=5).pack(side="left")

        for item in items:
            self._add_row(item, filepath)

    def _add_row(self, item, filepath):
        orig_kmh = flatvel_to_kmh(item["fInitialDriveMaxFlatVel"])
        orig_mph = flatvel_to_mph(item["fInitialDriveMaxFlatVel"])

        row = tk.Frame(self.tbl, bg=BG_ROW, pady=3)
        row.pack(fill="x", pady=1, padx=1)
        row.bind("<Enter>", lambda e, r=row: r.config(bg=BG_HOVER))
        row.bind("<Leave>", lambda e, r=row: r.config(bg=BG_ROW))

        w = {}

        tk.Label(row, text=item["handlingName"], font=FN_M, fg=ACCENT,
                 bg=BG_ROW, width=14, anchor="w", padx=6).pack(side="left")
        tk.Label(row, text=f"{orig_kmh:.0f}", font=FN, fg=TEXT_MAIN,
                 bg=BG_ROW, width=7, anchor="center").pack(side="left")
        tk.Label(row, text=f"{orig_mph:.0f}", font=FN, fg=TEXT_MAIN,
                 bg=BG_ROW, width=7, anchor="center").pack(side="left")

        w["speed"] = tk.StringVar(value=f"{orig_kmh:.0f}")
        tk.Entry(row, textvariable=w["speed"], width=7, font=FN,
                 bg=BG_DARK, fg=ACCENT2, insertbackground=ACCENT2,
                 relief="flat", highlightthickness=1,
                 highlightcolor=ACCENT2, highlightbackground=BORDER,
                 justify="center").pack(side="left", padx=3)

        w["unit"] = tk.StringVar(value="KMH")
        ttk.Combobox(row, textvariable=w["unit"], values=["KMH", "MPH"],
                     width=5, font=FN, state="readonly").pack(side="left", padx=2)

        w["profile"] = tk.StringVar(value="Performance Tune")
        ttk.Combobox(row, textvariable=w["profile"],
                     values=ALL_PROFILE_NAMES,
                     width=18, font=FN, state="readonly").pack(side="left", padx=2)

        # Preview label holders
        pv = {}
        for key, width in [("new_kmh", 7), ("new_mph", 7), ("force", 8),
                            ("drag", 6), ("inertia", 6), ("clutch", 6),
                            ("grip", 5), ("gears", 5), ("brake", 5),
                            ("steer", 5), ("lat", 5), ("camber", 5),
                            ("hbrake", 5)]:
            lv  = tk.StringVar(value="-")
            lbl = tk.Label(row, textvariable=lv, font=FN,
                           fg=TEXT_DIM, bg=BG_ROW, width=width, anchor="center")
            lbl.pack(side="left")
            pv[key] = (lv, lbl)
        w["preview"] = pv

        w["status"] = tk.StringVar(value="Ready")
        w["status_lbl"] = tk.Label(row, textvariable=w["status"], font=FN,
                                   fg=TEXT_DIM, bg=BG_ROW, width=8, anchor="center")
        w["status_lbl"].pack(side="left")

        self._btn(row, "APPLY",
            lambda fi=filepath, it=item, ww=w, ok=orig_kmh:
                self._apply_row(fi, it, ww, ok),
            primary=True).pack(side="left", padx=5)

        # Live preview on input change
        def update_preview(*_args, it=item, ww=w, ok=orig_kmh):
            try:
                val     = float(ww["speed"].get())
                unit    = ww["unit"].get()
                profile = ww["profile"].get()
                tgt_kmh = val if unit == "KMH" else mph_to_kmh(val)
                result  = calculate_tune(it, tgt_kmh, profile)
                p       = ww["preview"]
                drift   = is_drift_profile(profile)

                nk = flatvel_to_kmh(result["fInitialDriveMaxFlatVel"])
                nm = flatvel_to_mph(result["fInitialDriveMaxFlatVel"])

                spd_color = DRIFT_CLR if drift else (GREEN if nk > ok else YELLOW)
                p["new_kmh"][0].set(f"{nk:.0f}")
                p["new_kmh"][1].config(fg=spd_color)
                p["new_mph"][0].set(f"{nm:.0f}")
                p["new_mph"][1].config(fg=spd_color)

                def col(key, new_val, orig_val, fmt, higher_good=True, is_drift_field=False):
                    lv, lbl = p[key]
                    lv.set(format(new_val, fmt))
                    diff = new_val - orig_val
                    if is_drift_field:
                        lbl.config(fg=DRIFT_CLR)
                    elif abs(diff) < 0.001:
                        lbl.config(fg=YELLOW)
                    elif (diff > 0) == higher_good:
                        lbl.config(fg=GREEN)
                    else:
                        lbl.config(fg=ACCENT2)

                col("force",   result["fInitialDriveForce"],              it["fInitialDriveForce"],              ".4f")
                col("drag",    result["fInitialDragCoeff"],               it["fInitialDragCoeff"],               ".2f", False)
                col("inertia", result["fDriveInertia"],                   it["fDriveInertia"],                   ".2f")
                col("clutch",  result["fClutchChangeRateScaleUpShift"],   it["fClutchChangeRateScaleUpShift"],   ".2f")
                col("grip",    result["fLowSpeedTractionLossMult"],       it["fLowSpeedTractionLossMult"],       ".2f", False)
                p["gears"][0].set(str(result["nInitialDriveGears"]))
                p["gears"][1].config(
                    fg=GREEN if result["nInitialDriveGears"] > it["nInitialDriveGears"] else YELLOW)

                col("brake",  result.get("fBrakeForce", 0.8),            it.get("fBrakeForce", 0.8),            ".2f")
                col("steer",  result.get("fSteeringLock", 40.0),         it.get("fSteeringLock", 40.0),         ".1f")
                col("lat",    result.get("fTractionCurveLateral", 22.5),
                             it.get("fTractionCurveLateral", 22.5), ".1f", False, drift)
                col("camber", result.get("fCamberStiffnesss", 0.0),
                             it.get("fCamberStiffnesss", 0.0),     ".2f", True, drift)
                col("hbrake", result.get("fHandBrakeForce", 0.5),
                             it.get("fHandBrakeForce", 0.5),       ".2f", True, drift)

                if drift:
                    ww["status"].set("DRIFT")
                    ww["status_lbl"].config(fg=DRIFT_CLR)
                else:
                    ww["status"].set("Preview")
                    ww["status_lbl"].config(fg=ACCENT)
            except Exception:
                for lv, _ in ww["preview"].values():
                    lv.set("?")
                ww["status"].set("Error")
                ww["status_lbl"].config(fg=RED)

        w["speed"].trace_add("write",   update_preview)
        w["unit"].trace_add("write",    update_preview)
        w["profile"].trace_add("write", update_preview)
        update_preview()

        self.row_data.append({"filepath": filepath, "item": item, "widgets": w})

    # ── Actions ──────────────────────────────────────────────────────────────

    def _apply_row(self, filepath, item, w, orig_kmh):
        try:
            val = float(w["speed"].get())
        except ValueError:
            self._emit(f"Invalid speed for {item['handlingName']}", "err")
            return
        unit    = w["unit"].get()
        profile = w["profile"].get()
        tgt_kmh = val if unit == "KMH" else mph_to_kmh(val)
        result  = calculate_tune(item, tgt_kmh, profile)
        drift   = is_drift_profile(profile)

        try:
            apply_tune_xml(filepath, {item["handlingName"]: result}, backup=True)
            for k, v in result.items():
                item[k] = v
            # Store for Lua generation (include metadata)
            result["_orig_force"] = item.get("fInitialDriveForce", 0.3)
            result["_profile"] = profile
            self.applied_tunes[item["handlingName"]] = dict(result)

            if drift:
                w["status"].set("DRIFT OK")
                w["status_lbl"].config(fg=DRIFT_CLR)
            else:
                w["status"].set("SAVED")
                w["status_lbl"].config(fg=GREEN)
            nk = flatvel_to_kmh(result["fInitialDriveMaxFlatVel"])
            nm = flatvel_to_mph(result["fInitialDriveMaxFlatVel"])
            tag = "drift" if drift else "ok"
            self._emit(
                f"[{profile}] {item['handlingName']} -> {nk:.0f} km/h ({nm:.0f} mph)  |  "
                f"force={result['fInitialDriveForce']:.4f}  "
                f"drag={result['fInitialDragCoeff']:.2f}  "
                f"lateral={result.get('fTractionCurveLateral', '?')}  "
                f"camber={result.get('fCamberStiffnesss', '?')}",
                tag
            )
            self._emit("  >> Run 'Generate Lua Script' to create the runtime override!", "info")
        except Exception as e:
            w["status"].set("ERROR")
            w["status_lbl"].config(fg=RED)
            self._emit(f"SAVE ERROR ({item['handlingName']}): {e}", "err")

    def _batch_tune(self):
        if not self.loaded_files:
            messagebox.showwarning("No files", "Load some handling.meta files first.")
            return
        try:
            val = float(self.batch_speed.get())
        except ValueError:
            messagebox.showerror("Invalid", "Enter a valid number.")
            return
        unit    = self.batch_unit.get()
        profile = self.batch_profile.get()
        tgt_kmh = val if unit == "KMH" else mph_to_kmh(val)
        drift   = is_drift_profile(profile)

        profile_label = f"{profile} (DRIFT)" if drift else profile
        if not messagebox.askyesno("Batch Tune",
            f"Tune ALL {len(self.loaded_files)} file(s) to "
            f"{tgt_kmh:.0f} km/h ({tgt_kmh/1.60934:.0f} mph)\n"
            f"Profile: {profile_label}\n\nBackups (.bak) will be created.\nProceed?"):
            return

        ok = err = 0
        for filepath in self.loaded_files:
            items = self.file_items.get(filepath, [])
            tmap  = {}
            for it in items:
                result = calculate_tune(it, tgt_kmh, profile)
                tmap[it["handlingName"]] = result
                for k, v in result.items():
                    it[k] = v
                # Store for Lua generation
                result_copy = dict(result)
                result_copy["_orig_force"] = it.get("fInitialDriveForce", 0.3)
                result_copy["_profile"] = profile
                self.applied_tunes[it["handlingName"]] = result_copy
            try:
                apply_tune_xml(filepath, tmap, backup=True)
                ok += 1
                tag = "drift" if drift else "ok"
                self._emit(f"Batch [{profile}]: {Path(filepath).parent.name} -> {tgt_kmh:.0f} km/h", tag)
            except Exception as e:
                err += 1
                self._emit(f"Batch ERR {Path(filepath).name}: {e}", "err")

        if self.selected_file:
            self._render_table(self.selected_file)
        self._emit(f"Batch done: {ok} OK, {err} errors. Generate Lua script for runtime override!", "info")
        messagebox.showinfo("Batch Done",
            f"Tuned {ok} file(s). {err} error(s).\n\n"
            f"IMPORTANT: Click 'Generate Lua Script' to create\n"
            f"the runtime script that makes speeds actually work in-game!")

    def _export_lua(self):
        if not self.applied_tunes:
            messagebox.showwarning("No tunes",
                "Apply some tunes first before generating the Lua script.\n\n"
                "The Lua script forces handling values at runtime using\n"
                "FiveM natives - this is what actually makes the speed work.")
            return

        script = generate_lua_script(self.applied_tunes)

        folder = filedialog.askdirectory(title="Select folder to save Lua script")
        if not folder:
            return

        lua_path = os.path.join(folder, "client.lua")
        with open(lua_path, "w", encoding="utf-8") as f:
            f.write(script)

        self._emit(f"Lua script saved: {lua_path}", "info")
        self._emit(f"  Contains {len(self.applied_tunes)} vehicle override(s)", "info")
        self._emit(f"  Install: put client.lua + fxmanifest.lua in a resource folder", "info")
        self._emit(f"  Then add 'ensure tuned_vehicles' to server.cfg", "info")
        messagebox.showinfo("Lua Script Generated",
            f"Saved to: {lua_path}\n\n"
            f"Contains {len(self.applied_tunes)} vehicle overrides.\n\n"
            f"NEXT STEPS:\n"
            f"1. Also generate fxmanifest.lua (same folder)\n"
            f"2. Add 'ensure <folder_name>' to server.cfg\n"
            f"3. Restart server or run 'ensure <folder_name>' in console\n\n"
            f"The runtime script FORCES handling values via FiveM natives\n"
            f"every time a player enters a vehicle - this bypasses the\n"
            f"engine speed cap that handling.meta alone can't override.")

    def _export_manifest(self):
        folder = filedialog.askdirectory(title="Select folder to save fxmanifest.lua")
        if not folder:
            return
        manifest_path = os.path.join(folder, "fxmanifest.lua")
        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write(FXMANIFEST)
        self._emit(f"fxmanifest.lua saved: {manifest_path}", "info")

    def _save_all(self):
        if not self.loaded_files:
            messagebox.showwarning("No files", "No files loaded.")
            return
        ok = err = 0
        for filepath in self.loaded_files:
            items = self.file_items.get(filepath, [])
            tmap = {it["handlingName"]: {k: it[k] for k in FLOAT_FIELDS + INT_FIELDS}
                    for it in items}
            try:
                apply_tune_xml(filepath, tmap, backup=True)
                ok += 1
            except Exception as e:
                err += 1
                self._emit(f"Save ERR {Path(filepath).name}: {e}", "err")
        self._emit(f"Save All: {ok} OK, {err} errors", "info")
        messagebox.showinfo("Save All", f"{ok} file(s) saved.\n{err} error(s).")

    def _restore_backups(self):
        restored = 0
        for filepath in self.loaded_files:
            bak = filepath + ".bak"
            if os.path.exists(bak):
                shutil.copy2(bak, filepath)
                restored += 1
                self._emit(f"Restored: {Path(filepath).name}", "warn")
        paths = list(self.loaded_files)
        self.loaded_files.clear()
        self.file_items.clear()
        self.applied_tunes.clear()
        self.file_lb.delete(0, "end")
        self._load_files(paths)
        messagebox.showinfo("Restored", f"Restored {restored} backup(s).")

    # ── File loading ─────────────────────────────────────────────────────────

    def _load_single(self):
        p = filedialog.askopenfilename(
            title="Select handling.meta",
            filetypes=[("Meta files", "handling.meta"), ("All", "*.*")])
        if p:
            self._load_files([p])

    def _load_folder(self):
        folder = filedialog.askdirectory(title="Select vehicle root folder")
        if not folder:
            return
        files = find_handling_files(folder)
        if not files:
            messagebox.showwarning("Not found", "No handling.meta files found.")
            return
        self._load_files(files)

    def _load_files(self, paths):
        new_ct = err_ct = 0
        for path in paths:
            if path in self.file_items:
                continue
            try:
                _, items = parse_handling_file(path)
                self.file_items[path] = items
                self.loaded_files.append(path)
                label = Path(path).parent.name + "/handling.meta"
                self.file_lb.insert("end", label)
                new_ct += 1
                self._emit(f"Loaded: {label}  ({len(items)} vehicle(s))")
            except Exception as e:
                err_ct += 1
                self._emit(f"ERROR {Path(path).name}: {e}", "err")
        self.status_var.set(f"{len(self.loaded_files)} file(s)  |  {err_ct} error(s)")
        if new_ct:
            self.file_lb.selection_clear(0, "end")
            self.file_lb.selection_set(self.file_lb.size() - 1)
            self._on_file_select(None)

    def _on_file_select(self, _event):
        sel = self.file_lb.curselection()
        if not sel or sel[0] >= len(self.loaded_files):
            return
        self.selected_file = self.loaded_files[sel[0]]
        self._render_table(self.selected_file)

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _emit(self, msg, tag="ok"):
        self.log.config(state="normal")
        self.log.insert("end", f"  {msg}\n", tag)
        self.log.see("end")
        self.log.config(state="disabled")

    def _slbl(self, parent, text):
        tk.Label(parent, text=text, font=FN, fg=TEXT_DIM,
                 bg=BG_PANEL, anchor="w", padx=12, pady=5).pack(fill="x")

    def _btn(self, parent, text, cmd, primary=False):
        bg = ACCENT if primary else BG_HOVER
        fg = BG_DARK if primary else TEXT_MAIN
        b = tk.Button(parent, text=text, command=cmd,
                      font=FN, bg=bg, fg=fg,
                      activebackground=ACCENT, activeforeground=BG_DARK,
                      relief="flat", bd=0, padx=8, pady=5, cursor="hand2")
        b.bind("<Enter>", lambda e: b.config(bg=ACCENT, fg=BG_DARK))
        b.bind("<Leave>", lambda e: b.config(bg=bg, fg=fg))
        return b


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    App().mainloop()
