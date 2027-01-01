"""one_browser.py - which browser a script opens. On its own each script asks Playwright for what it always did. A program that brings the skill names ONE browser (ALGROW_CHROME, a path):
then every launch starts that one, and when it fails its own error is the answer: no second try with another browser. ALGROW_BROWSER=fallback: there is no Chrome, Playwright's own is meant."""
import os


def named():
    return os.environ.get("ALGROW_CHROME") or ""


def how(**k):
    """the arguments of chromium.launch"""
    if named():
        k.pop("channel", None)
        return {**k, "executable_path": named()}
    if os.environ.get("ALGROW_BROWSER") == "fallback":
        k.pop("channel", None)
    return k
