import pytest
import subprocess
import tempfile
import os
import csv
from src.main import parse_float, escape_sql_string, escape_copy_field, validate_table_name, process_csv

def test_parse_float_decimal_comma():
    assert parse_float("-23,2237") == -23.2237
    assert parse_float("46.6333") == 46.6333
    assert parse_float("  -12,5  ") == -12.5

def test_parse_float_invalid_and_nan():
    with pytest.raises(ValueError):
        parse_float("abc")
    with pytest.raises(ValueError):
        parse_float("")
    with pytest.raises(ValueError):
        parse_float(None)
    with pytest.raises(ValueError):
        parse_float("NaN")
    with pytest.raises(ValueError):
        parse_float("Infinity")
    with pytest.raises(ValueError):
        parse_float("-Inf")

def test_validate_table_name():
    assert validate_table_name("locations") == "locations"
    assert validate_table_name("public.locations") == "public.locations"
    with pytest.raises(ValueError):
        validate_table_name("locations; DROP TABLE users;")
    with pytest.raises(ValueError):
        validate_table_name("123table")

def test_escape_sql_string():
    assert escape_sql_string("O'Connor") == "'O''Connor'"
    assert escape_sql_string("São Paulo's") == "'São Paulo''s'"
    assert escape_sql_string(None) == "NULL"
    assert escape_sql_string("") == "NULL"

def test_escape_copy_field():
    assert escape_copy_field("hello\tworld") == "hello\\tworld"
    assert escape_copy_field(None) == "\\N"

def test_converter_integration_sample():
    sample_path = "examples/sample.csv"
    assert os.path.exists(sample_path)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        rejects_path = os.path.join(tmpdir, "rejects.csv")
        output_path = os.path.join(tmpdir, "output.sql")
        
        cmd = [
            "python3", "src/main.py",
            "--input", sample_path,
            "--table", "locations",
            "--mode", "insert",
            "--rejects", rejects_path,
            "--output", output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0
        
        assert os.path.exists(output_path)
        with open(output_path, 'r', encoding='utf-8') as f:
            sql_content = f.read()
            
        assert "ST_SetSRID(ST_MakePoint(-46.6333, -23.5505), 4326)" in sql_content
        assert "ST_SetSRID(ST_MakePoint(-43.1729, -22.9068), 4326)" in sql_content
        assert "São Paulo''s Central" in sql_content
        
        assert os.path.exists(rejects_path)
        with open(rejects_path, 'r', encoding='utf-8') as rf:
            reader = csv.DictReader(rf)
            reject_rows = list(reader)
            assert len(reject_rows) == 4
            for row in reject_rows:
                assert "reject_reason" in row
                assert len(row["reject_reason"]) > 0

def test_dry_run_mode():
    sample_path = "examples/sample.csv"
    cmd = [
        "python3", "src/main.py",
        "--input", sample_path,
        "--dry-run"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0
    assert "DRY RUN SUMMARY" in result.stdout
    assert "Total read: 7" in result.stdout
    assert "Valid rows: 3" in result.stdout
    assert "Rejected rows: 4" in result.stdout

def test_copy_mode():
    sample_path = "examples/sample.csv"
    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = os.path.join(tmpdir, "output.sql")
        cmd = [
            "python3", "src/main.py",
            "--input", sample_path,
            "--mode", "copy",
            "--output", output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0
        
        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "COPY locations" in content
            assert "FROM STDIN;" in content
            assert "POINT(-46.6333 -23.5505)" in content
            assert "\\." in content
