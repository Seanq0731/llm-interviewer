"""A3a-specific evidence shape and deterministic route/magnitude rules.

The shared V2.5 classifier still owns API calls, repairs, transport handling and
conversation limits. This module contains only A3a validation/scoring/targets.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re
from item_specs.a3a import ITEM_IDS, OPTIONS, TIMING, ROUTES

FACTS = ("baseline_weight", "end_weight", "weight_change", "percent_change")
_SMALL = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(20)))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))


def _number(text):
    text = text.lower().replace(",", "").strip()
    try:
        return Decimal(text)
    except InvalidOperation:
        words = text.replace("-", " ").split()
        total = current = 0
        if not words:
            raise ValueError("Empty number")
        for word in words:
            if word == "and":
                continue
            if word in _SMALL:
                current += _SMALL[word]
            elif word in _TENS:
                current += _TENS[word]
            elif word == "hundred" and current:
                current *= 100
            elif word == "thousand" and current:
                total += current * 1000
                current = 0
            else:
                raise ValueError("Unsupported numeric text")
        return Decimal(total + current)


def parse_measurement(text):
    """Parse a verbatim measurement; kg is the common mass unit."""
    match = re.fullmatch(r"\s*([-+]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)|[a-z -]+?)\s*(pounds?|lbs?\.?|kilograms?|kgs?\.?|percent|per cent|%)\s*", text, re.I)
    if not match:
        raise ValueError("Measurement needs a number and explicit unit")
    value = _number(match.group(1))
    if not value.is_finite() or value < 0:
        raise ValueError("Measurement must be finite and nonnegative")
    unit = match.group(2).lower().rstrip(".")
    if unit in ("%", "percent", "per cent"):
        return value, "percent"
    if unit.startswith("pound") or unit in ("lb", "lbs"):
        value *= Decimal("0.45359237")
    return value, "mass"


def make_template(item_id):
    from mini_llm_classifier_v25 import _empty_part
    return {
        "item_id": item_id, "coverage_complete": False,
        "patterns": [{"context": "Selected episode account", "same_pattern": False,
            "symptom_options": {k: _empty_part() for k in OPTIONS},
            "timing": {k: _empty_part() for k in TIMING}, "weight_measurements": []}],
        "off_topic": False, "safety_flag": False, "reason": "Evidence-based explanation",
    }


def classification_schema(item_id):
    from mini_llm_classifier_v25 import _object, _part_schema
    fact = _object({"text": {"type": "string"}, "evidence_quotes": {"type": "array", "items": {"type": "string"}, "maxItems": 2}})
    observation = _object(dict({"precision": {"type": "string", "enum": ["EXACT", "APPROXIMATE", "UNKNOWN"]}}, **{k: deepcopy(fact) for k in FACTS}))
    pattern = _object({"context": {"type": "string"}, "same_pattern": {"type": "boolean"},
        "symptom_options": _object({k: _part_schema() for k in OPTIONS}),
        "timing": _object({k: _part_schema() for k in TIMING}),
        "weight_measurements": {"type": "array", "items": observation, "maxItems": 6}})
    return _object({"item_id": {"type": "string", "enum": [item_id]}, "coverage_complete": {"type": "boolean"},
        "patterns": {"type": "array", "items": pattern, "minItems": 1, "maxItems": 6},
        "off_topic": {"type": "boolean"}, "safety_flag": {"type": "boolean"}, "reason": {"type": "string"}})


def validate(data, item_id, response):
    from mini_llm_classifier_v25 import _keys, _fail, _quotes, _validate_part
    _keys(data, make_template(item_id), "/")
    if data["item_id"] != item_id or item_id not in ITEM_IDS:
        _fail("ITEM_ID_MISMATCH", "/item_id")
    for key in ("coverage_complete", "off_topic", "safety_flag"):
        if type(data[key]) is not bool:
            _fail("INVALID_BOOLEAN", "/" + key)
    if not isinstance(data["reason"], str) or not data["reason"].strip():
        _fail("EMPTY_REASON", "/reason")
    if not isinstance(data["patterns"], list) or not 1 <= len(data["patterns"]) <= 6:
        _fail("INVALID_PATTERNS", "/patterns")
    for index, pattern in enumerate(data["patterns"]):
        path = "/patterns/" + str(index)
        _keys(pattern, make_template(item_id)["patterns"][0], path)
        if not isinstance(pattern["context"], str) or not pattern["context"].strip():
            _fail("EMPTY_CONTEXT", path + "/context")
        if type(pattern["same_pattern"]) is not bool:
            _fail("INVALID_BOOLEAN", path + "/same_pattern")
        for field, keys in (("symptom_options", OPTIONS), ("timing", TIMING)):
            _keys(pattern[field], keys, path + "/" + field)
            for name, part in pattern[field].items():
                _validate_part(part, response, path + "/" + field + "/" + name)
        observations = pattern["weight_measurements"]
        if not isinstance(observations, list) or len(observations) > 6:
            _fail("INVALID_WEIGHT_MEASUREMENTS", path)
        for offset, observation in enumerate(observations):
            where = path + "/weight_measurements/" + str(offset)
            _keys(observation, ("precision",) + FACTS, where)
            if observation["precision"] not in ("EXACT", "APPROXIMATE", "UNKNOWN"):
                _fail("INVALID_MEASUREMENT_PRECISION", where)
            present = False
            for name in FACTS:
                fact = observation[name]
                _keys(fact, ("text", "evidence_quotes"), where + "/" + name)
                text = fact["text"]
                if not isinstance(text, str):
                    _fail("INVALID_MEASUREMENT_TEXT", where + "/" + name)
                _quotes(fact["evidence_quotes"], response, where + "/" + name)
                if not text:
                    if fact["evidence_quotes"]:
                        _fail("EMPTY_MEASUREMENT_WITH_QUOTES", where + "/" + name)
                    continue
                present = True
                if not any(text in quote for quote in fact["evidence_quotes"]):
                    _fail("UNGROUNDED_MEASUREMENT", where + "/" + name)
                try:
                    value, kind = parse_measurement(text)
                    if (name == "percent_change") != (kind == "percent"):
                        raise ValueError("Wrong measurement dimension")
                    if name in ("baseline_weight", "end_weight") and value <= 0:
                        raise ValueError("Body weight must be positive")
                except (ValueError, InvalidOperation):
                    _fail("INVALID_MEASUREMENT_VALUE", where + "/" + name)
            if not present:
                _fail("EMPTY_WEIGHT_OBSERVATION", where)
    return deepcopy(data)


def weight_magnitude(observations):
    """Only Python calculates the >=5% threshold, using exact participant facts."""
    estimates = []
    unresolved = False
    for observation in observations:
        if observation["precision"] != "EXACT":
            unresolved = True
            continue
        values = {k: parse_measurement(observation[k]["text"])[0] for k in FACTS if observation[k]["text"]}
        ratios = []
        if "percent_change" in values:
            ratios.append(values["percent_change"])
        baseline = values.get("baseline_weight")
        if baseline:
            if "end_weight" in values:
                ratios.append(abs(values["end_weight"] - baseline) / baseline * 100)
            if "weight_change" in values:
                ratios.append(values["weight_change"] / baseline * 100)
        if not ratios:
            unresolved = True
        estimates.extend(ratios)
    statuses = {"MET" if value >= Decimal("5") else "NOT_MET" for value in estimates}
    if len(statuses) > 1:
        status = "CONFLICTING"
    elif unresolved or not statuses:
        status = "UNKNOWN"
    else:
        status = next(iter(statuses))
    return {"status": status, "percent_estimates": [str(value) for value in estimates],
            "threshold_percent": "5", "decision_source": "PYTHON_QUOTED_MEASUREMENTS"}


def _and_code(statuses):
    if "NOT_MET" in statuses:
        return "NO"
    if statuses and all(value == "MET" for value in statuses):
        return "YES"
    return "UNCLEAR"


def _or_code(codes):
    if "YES" in codes:
        return "YES"
    if codes and all(code == "NO" for code in codes):
        return "NO"
    return "UNCLEAR"


def derive(assessment):
    details = []
    for index, pattern in enumerate(assessment["patterns"]):
        criteria = {k: part["status"] for k, part in pattern["symptom_options"].items()}
        criteria.update({k: part["status"] for k, part in pattern["timing"].items()})
        magnitude = weight_magnitude(pattern["weight_measurements"])
        criteria["weight_magnitude"] = magnitude["status"]
        routes = {name: {"criteria": {k: criteria[k] for k in required},
                           "code": _and_code([criteria[k] for k in required])} for name, required in ROUTES.items()}
        code = _or_code([route["code"] for route in routes.values()])
        criteria["appetite_or_weight"] = {"YES": "MET", "NO": "NOT_MET", "UNCLEAR": "UNKNOWN"}[code]
        details.append({"pattern_index": index, "context": pattern["context"], "criteria": criteria,
                        "routes": routes, "weight_calculation": magnitude, "code": code})
    code = _or_code([part["code"] for part in details])
    if assessment["safety_flag"] or assessment["off_topic"] or not assessment["coverage_complete"]:
        code = "UNCLEAR"
    return code, details


def plan_targets(assessment, details):
    selected = next((d for d in details if d["code"] == "UNCLEAR"), details[0])
    index = selected["pattern_index"]
    pattern = assessment["patterns"][index]
    viable = [(name, route) for name, route in selected["routes"].items() if route["code"] == "UNCLEAR"]
    if not viable:
        return index, (["episode_coverage"] if not assessment["coverage_complete"] else []), [], []
    name, route = min(viable, key=lambda pair: sum(value != "MET" for value in pair[1]["criteria"].values()))
    unresolved = [key for key, status in route["criteria"].items() if status in ("UNKNOWN", "CONFLICTING")]
    conflicts = []
    for key, status in route["criteria"].items():
        if status != "CONFLICTING":
            continue
        if key == "weight_magnitude":
            # The shared planner requires a list of quote pairs, not flat quotes.
            measurements = pattern["weight_measurements"]
            candidates = []
            for observation in measurements:
                local_status = weight_magnitude([observation])["status"]
                texts = [observation[fact]["text"] for fact in ("percent_change", "weight_change", "end_weight", "baseline_weight") if observation[fact]["text"]]
                if texts:
                    candidates.append((local_status, texts[0]))
            yes = next((text for status, text in candidates if status == "MET"), None)
            no = next((text for status, text in candidates if status == "NOT_MET"), None)
            if yes and no and yes != no:
                conflicts.append([no, yes])
            else:
                texts = list(dict.fromkeys(observation[fact]["text"] for observation in measurements for fact in ("percent_change", "weight_change", "end_weight", "baseline_weight") if observation[fact]["text"]))
                if len(texts) >= 2:
                    conflicts.append(texts[:2])
        else:
            part = pattern["symptom_options"].get(key, pattern["timing"].get(key))
            conflicts.append(list(part["evidence_quotes"]))
    primary = ["contradiction"] if conflicts else list(unresolved)
    if not assessment["coverage_complete"]:
        primary.append("episode_coverage")
    return index, primary, unresolved, conflicts
