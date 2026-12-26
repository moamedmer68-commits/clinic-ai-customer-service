"""Canonical doctor roster, aliases, and specialization constants."""
from __future__ import annotations

from typing import Literal

DoctorName = Literal[
    "kevin anderson",
    "robert martinez",
    "susan davis",
    "daniel miller",
    "sarah wilson",
    "michael green",
    "lisa brown",
    "jane smith",
    "emily johnson",
    "john doe",
]

SpecializationName = Literal[
    "general_dentist",
    "cosmetic_dentist",
    "prosthodontist",
    "pediatric_dentist",
    "emergency_dentist",
    "oral_surgeon",
    "orthodontist",
]

ALLOWED_DOCTORS: frozenset[str] = frozenset({
    "kevin anderson",
    "robert martinez",
    "susan davis",
    "daniel miller",
    "sarah wilson",
    "michael green",
    "lisa brown",
    "jane smith",
    "emily johnson",
    "john doe",
})

DOCTOR_ALIASES: dict[str, tuple[str, ...]] = {
    "kevin anderson": ("كيفن أندرسون", "كيفن اندرسون", "كيفين اندرسون", "كيفين أندرسون"),
    "robert martinez": ("روبرت مارتينيز", "روبرت مارتنيز"),
    "susan davis": ("سوزان ديفيس", "سوزان ديفس"),
    "daniel miller": ("دانيال ميلر", "دانييل ميلر"),
    "sarah wilson": ("سارة ويلسون", "ساره ويلسون"),
    "michael green": ("مايكل جرين", "مايكل غرين"),
    "lisa brown": ("ليزا براون", "ليسا براون"),
    "jane smith": ("جين سميث",),
    "emily johnson": ("إيميلي جونسون", "ايميلي جونسون", "إميلي جونسون", "اميلي جونسون"),
    "john doe": ("جون دو",),
}
