"""
OMNICORP Ω — a 40,000,000-agent AI company in a Python package.

Quick start (no keys, no network):

    from omnicorp import Company
    company = Company()
    print(company.census())
    print(company.launch_project("Harden our RAG pipeline")["memo"])

Every seat in 0..39,999,999 resolves to a real employee with a unique brain,
a place in the hierarchy, and a memory that does not grow.
"""
from .config import HEADCOUNT, VERSION
from .company import Agent, Company
from .hierarchy import HIERARCHY, Hierarchy, Seat
from .brain import Brain
from .cognition import GeniusProtocol, Thought
from .memory import BrainMemory, EngramStore, HolographicMemory
from .learning import TrainingLoop
from .taxonomy import CATALOG

__version__ = VERSION

__all__ = [
    "Company", "Agent", "Brain", "Seat", "Hierarchy", "HIERARCHY",
    "GeniusProtocol", "Thought", "BrainMemory", "EngramStore",
    "HolographicMemory", "TrainingLoop", "CATALOG", "HEADCOUNT", "VERSION",
]
