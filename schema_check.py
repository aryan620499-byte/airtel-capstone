SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {"type": "str", "required": True, "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]},
    "contract": {"type": "str", "required": True, "allowed": ["month-to-month", "one-year", "two-year"]},
    "tenure_months": {"type": "int", "required": True, "min": 1, "max": 72},
    "monthly_charges_inr": {"type": "float", "required": True, "min": 1, "max": 3000},
    "support_calls_30d": {"type": "int", "required": True, "min": 0, "max": 20},
    "autopay": {"type": "str", "required": True, "allowed": ["Yes", "No"]},
}

def safe_int(val):
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None

def safe_float(val):
    try:
        return float(val)
    except (ValueError, TypeError):
        return None

def validate_record(record, schema):
    violations = []
    for field, rules in schema.items():
        val = record.get(field)
        
        # Check required
        if rules.get("required") and (val is None or str(val).strip() == "" or str(val).strip().lower() in ["na", "null", "none"]):
            violations.append((field, "required"))
            continue # Stop further checks on this field if missing
            
        if val is not None and str(val).strip() != "" and str(val).strip().lower() not in ["na", "null", "none"]:
            # Check type
            if rules.get("type") == "int":
                if safe_int(val) is None:
                    violations.append((field, "type"))
                else:
                    # Check min/max
                    v = safe_int(val)
                    if "min" in rules and v < rules["min"]:
                        violations.append((field, "min"))
                    if "max" in rules and v > rules["max"]:
                        violations.append((field, "max"))
            elif rules.get("type") == "float":
                if safe_float(val) is None:
                    violations.append((field, "type"))
                else:
                    v = safe_float(val)
                    if "min" in rules and v < rules["min"]:
                        violations.append((field, "min"))
                    if "max" in rules and v > rules["max"]:
                        violations.append((field, "max"))
            elif rules.get("type") == "str":
                # Check allowed (exact match, no normalization)
                if "allowed" in rules and str(val) not in rules["allowed"]:
                    violations.append((field, "allowed"))
    return violations