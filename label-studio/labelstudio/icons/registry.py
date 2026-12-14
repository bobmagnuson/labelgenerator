"""Parametric icon families: registry, parameter schema, variant enumeration."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .shapes import normalise

FAMILIES: dict[str, "Family"] = {}


@dataclass
class Family:
    id: str
    category: str
    name: str
    fn: Callable
    params: dict            # name -> dict(type=choice|float|int|bool, default, choices|min|max)
    tags: list = field(default_factory=list)
    aliases: list = field(default_factory=list)
    variants: Callable | None = None     # () -> list[(suffix, name, params-dict)]

    def defaults(self) -> dict:
        return {k: v["default"] for k, v in self.params.items()}

    def build(self, **over):
        p = self.defaults()
        for k, v in over.items():
            if k in p:
                p[k] = v
        g = self.fn(**p)
        return normalise(g)


def family(id, category, name, params=None, tags=(), aliases=(), variants=None):
    def deco(fn):
        FAMILIES[id] = Family(id, category, name, fn, params or {}, list(tags), list(aliases), variants)
        return fn
    return deco


def choice(default, choices):
    return dict(type="choice", default=default, choices=list(choices))


def num(default, lo, hi, kind="float"):
    return dict(type=kind, default=default, min=lo, max=hi)


def flag(default=False):
    return dict(type="bool", default=default)
