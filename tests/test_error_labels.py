"""An error that quotes a long anchor must still be read as a failed edit.

Up to v1.1 the parser searched only the first 2,000 characters of an error message. The
reason comes after the quoted old_str, so edits with long anchors were counted as successes.

    python -m tests.test_error_labels
"""
from trajlab.normalize import _oh_err

for n in (1, 100, 5000):
    body = "x = 1\n" * n
    assert _oh_err(f"ERROR:\nNo replacement was performed, old_str `{body}` did not appear verbatim in /w/a.py.") == "nomatch", n
assert _oh_err("ERROR:\nNo replacement was performed. Multiple occurrences of old_str `x` in lines [1, 2].") == "multi"
assert _oh_err("The file /w/a.py has been edited.") is None
print("error labels ok")
