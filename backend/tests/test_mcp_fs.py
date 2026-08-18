import pytest
import os
import tempfile
from pathlib import Path
from app.tools.fs_server import (
    read_file,
    write_file,
    apply_unified_diff,
    rollback_file,
    list_directory,
    FilesystemSecurityError,
)


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


def test_write_and_read_file(temp_dir):
    target = temp_dir / "sample.txt"
    res_w = write_file(str(target), "Hello AIOS\nLine 2\nLine 3\n")
    assert res_w["success"] is True
    assert target.exists()

    res_r = read_file(str(target), start_line=2, max_lines=2)
    assert res_r["success"] is True
    assert res_r["start_line"] == 2
    assert "Line 2\nLine 3\n" in res_r["content"]


def test_backup_and_explicit_rollback(temp_dir):
    target = temp_dir / "state.py"
    write_file(str(target), "val = 10\n")
    
    # Overwrite
    write_file(str(target), "val = 99\n", create_backup=True)
    assert "val = 99" in target.read_text()

    # Rollback
    res_rb = rollback_file(str(target))
    assert res_rb["success"] is True
    assert "val = 10" in target.read_text()


def test_ast_syntax_error_triggers_automatic_rollback(temp_dir):
    target = temp_dir / "calc.py"
    original_code = "def add(a, b):\n    return a + b\n"
    write_file(str(target), original_code)

    # Intentionally broken diff with syntax error (missing colon, unbalanced parenthesis)
    broken_diff = """@@ -1,2 +1,2 @@
-def add(a, b):
-    return a + b
+def add(a, b
+    return a +++ 
"""
    res = apply_unified_diff(str(target), broken_diff, validate_python_ast=True)
    assert res["success"] is False
    assert res.get("rolled_back") is True
    assert "SyntaxError" in res["error"]

    # Verify original file content remained intact!
    assert target.read_text() == original_code


def test_security_filter_blocks_env_access(temp_dir):
    secret_file = temp_dir / ".env"
    with pytest.raises(FilesystemSecurityError):
        write_file(str(secret_file), "SECRET_KEY=" + "test-only-placeholder")


def test_list_directory(temp_dir):
    (temp_dir / "file1.txt").write_text("a")
    (temp_dir / "file2.txt").write_text("b")
    (temp_dir / "subfolder").mkdir()

    res = list_directory(str(temp_dir))
    assert res["success"] is True
    assert res["count"] >= 3
