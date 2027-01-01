"""Offline MVP only. No live router access or polling."""
from hna.mvp import from_environment
app = from_environment()
