from pathlib import Path
from setuptools import find_packages, setup

ROOT = Path(__file__).resolve().parent
requirements = [
    line.strip()
    for line in (ROOT / "requirements-runtime.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#")
]

setup(
    name="doctor-appointment-agentic",
    version="0.0.1",
    packages=find_packages(exclude=("tests", "tests.*", "dev", "dev.*")),
    py_modules=["agent", "main", "streamlit_ui", "ui_helpers", "knowledge_base",
                "patient_accounts", "security_controls"],
    install_requires=requirements,
    python_requires=">=3.10",
)
