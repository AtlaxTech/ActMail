"""Model boundary layer (TECH_DESIGN §2.1, §3.1).

The gateway returns ONLY Pydantic-validated domain objects. Raw model
output is a *proposal*; it becomes a *system fact* only after schema
validation. This package owns that boundary.
"""
