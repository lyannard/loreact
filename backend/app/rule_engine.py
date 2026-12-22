"""Closed rule language. No expressions, code generation or external actions."""

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ENGINE = "components-1"
FIELDS = (
    "sku",
    "name",
    "category",
    "material",
    "diameter",
    "length",
    "pitch",
    "pack",
    "cost",
)
Key = Literal[
    "sku", "name", "category", "material", "diameter", "length", "pitch", "pack", "cost"
]
Identity = Literal["category", "material", "diameter", "length", "pitch"]
Unit = Literal["mm", "cm", "in"]
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
Values = dict[Key, Annotated[str, Field(max_length=200)]]
FACTORS = {"mm": Decimal(1), "cm": Decimal(10), "in": Decimal("25.4")}


def norm(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Units(Strict):
    canonical: Literal["mm"]
    allowed: list[Unit] = Field(min_length=1, max_length=3)


class Price(Strict):
    currency: Literal["IDR"]
    rounding: Literal["HALF_UP"]
    scale: Literal[2]


class Rule(Strict):
    schemaVersion: Literal[1]
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    requiredFields: list[Key] = Field(min_length=2, max_length=9)
    identityFields: list[Identity] = Field(min_length=1, max_length=5)
    materialAliases: dict[Text, Text] = Field(max_length=100)
    unitPolicy: Units
    pricePolicy: Price
    onMissing: Literal["review"]
    onMatch: Literal["review"]

    @model_validator(mode="before")
    @classmethod
    def shape(cls, v):
        if isinstance(v, dict):
            aliases = v.get("materialAliases")
            if type(v.get("schemaVersion")) is not int or (
                isinstance(aliases, dict)
                and len(set(norm(x) for x in aliases)) != len(aliases)
            ):
                raise ValueError("Invalid version or conflicting aliases")
        return v

    @model_validator(mode="after")
    def validate_dependencies(self):
        required = set(self.requiredFields)
        if not {"sku", "name", *self.identityFields} <= required or (
            "cost" in required and "pack" not in required
        ):
            raise ValueError("Include SKU, name, identity columns and pack for cost")
        for group in (
            self.requiredFields,
            self.identityFields,
            self.unitPolicy.allowed,
        ):
            if len(group) != len(set(group)):
                raise ValueError("Repeated value")
        aliases = {norm(k): norm(v) for k, v in self.materialAliases.items()}
        if any(v in aliases and aliases[v] != v for v in aliases.values()):
            raise ValueError("Conflicting aliases")
        return self


class Example(Strict):
    values: Values
    unit: Unit
    compare: Values | None = None
    expected: Literal["Pass", "Review", "Candidate", "Distinct"]


def normalize(rule, source, unit):
    values = {}
    issues = []
    aliases = {norm(k): norm(v) for k, v in rule.materialAliases.items()}
    if unit not in rule.unitPolicy.allowed:
        issues.append("Unsupported unit")
    with localcontext() as ctx:
        ctx.prec = 64
        for key in FIELDS:
            raw = (source.get(key) or "").strip()
            if not raw:
                if key in rule.requiredFields:
                    issues.append("Missing " + key)
                continue
            if key in ("diameter", "length", "pitch", "cost", "pack"):
                if (
                    not re.fullmatch(r"[0-9]{1,24}(?:\.[0-9]{1,12})?", raw)
                    or (key == "pack" and "." in raw)
                    or (key != "cost" and Decimal(raw) == 0)
                ):
                    issues.append("Invalid " + key)
                    continue
                number = Decimal(raw)
                if key in ("diameter", "length", "pitch"):
                    number *= FACTORS[unit]
                values[key] = format(number.normalize(), "f")
            else:
                values[key] = (
                    aliases.get(norm(raw), norm(raw)) if key == "material" else raw
                )
        if "cost" in values:
            if "pack" in values:
                values["unitCost"] = str(
                    (Decimal(values["cost"]) / Decimal(values["pack"])).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                )
            elif "Missing pack" not in issues:
                issues.append("Price needs a valid pack")
    return values, issues


def identity(rule, values):
    return tuple(norm(values[key]) for key in rule.identityFields)


def evaluate(rule, source, unit, compare=None):
    values, issues = normalize(rule, source, unit)
    status = "Pass"
    if compare is not None and not issues:
        other, problems = normalize(rule, compare, unit)
        if problems:
            issues.append("Incomplete comparison")
        elif identity(rule, values) == identity(rule, other):
            status = "Candidate"
        else:
            status = "Distinct"
    return dict(status="Review" if issues else status, values=values, issues=issues)


def check_cases(rule, examples):
    results = []
    for case in examples:
        result = evaluate(rule, case.values, case.unit, case.compare)
        results.append(
            dict(
                expected=case.expected, actual=result["status"], issues=result["issues"]
            )
        )
    first = examples[0]
    for key in rule.requiredFields:
        fields = {**first.values, key: ""}
        results.append(
            dict(
                expected="Review",
                actual=evaluate(rule, fields, first.unit)["status"],
                missing=key,
            )
        )
    return results


def assess(rule, rows, unit):
    groups = {}
    results = []
    for index, row in enumerate(rows):
        result = evaluate(rule, row, unit)
        if result["status"] == "Pass":
            groups.setdefault(identity(rule, result["values"]), []).append(index)
        results.append(result)
    for indices in groups.values():
        if len(indices) > 1:
            for i in indices:
                results[i].update(
                    status="Candidate", issues=["Possible match. Review separately."]
                )
    return results
