import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("CODEPAIR_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("CODEPAIR_SECRET", "test-secret-" + "x" * 40)
os.environ.setdefault("CODEPAIR_RATE_LIMITS", "off")
os.environ.setdefault("CODEPAIR_WARM", "0")
