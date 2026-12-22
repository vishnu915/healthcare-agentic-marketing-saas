import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./assessment-tests.db")
os.environ["LLM_PROVIDER"] = "simulation"
os.environ["SIMULATION_MODE"] = "true"
