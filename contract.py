import json

CONTRACT = {
    "reasoning": "string (one sentence)",
    "customer_name": "string or null",
    "product": "string or null",
    "issue_type": "one of: billing, technical, cancellation, other",
    "urgency": "one of: urgent, normal, low",
    "refund_requested": "boolean",
    "amount_inr": "number or null (a boolean is not a number)"
}

def clean_for_prompt(text):
    return " ".join(text.replace("!", "").split())

def build_prompt(text, feedback=""):
    contract_str = json.dumps(CONTRACT, indent=2)
    instruction = "Write only valid JSON following this contract:\n" + contract_str
    if feedback:
        instruction += f"\nYour previous response was invalid: {feedback}"
    return f"{instruction}\n\nMESSAGE: {text}"

def parse(raw):
    try:
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError("Not a JSON object")
        return result
    except Exception:
        raise ValueError("Parse error")

def check(result):
    problems = []
    for key, rule in CONTRACT.items():
        if key not in result:
            problems.append(f"missing key {key}")
            continue
        val = result[key]
        if "one of" in rule:
            allowed = [x.strip() for x in rule.split("one of:")[1].split(",")]
            if val not in allowed:
                problems.append(f"{key} not in {allowed}")
        elif rule == "boolean":
            if not isinstance(val, bool):
                problems.append(f"{key} is not boolean")
        elif "number or null" in rule:
            if val is not None and (not isinstance(val, (int, float)) or isinstance(val, bool)):
                problems.append(f"{key} is not a number or null")
        elif "string" in rule:
            if val is not None and not isinstance(val, str):
                problems.append(f"{key} is not a string")
    return problems