#!/usr/bin/env python3
import argparse
import csv
import sys
import os
import math
import re

def validate_table_name(table_name):
    if not table_name or not isinstance(table_name, str):
        raise ValueError("Invalid table name")
    # Allow schema.table or table names with alphanumeric and underscores
    # e.g. public.locations or locations
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*$', table_name):
        raise ValueError(f"Invalid table identifier '{table_name}': must be a valid SQL identifier")
    return table_name

def parse_float(val_str):
    if val_str is None:
        raise ValueError("Value is None")
    cleaned = str(val_str).strip()
    if not cleaned:
        raise ValueError("Value is empty")
    normalized = cleaned.replace(',', '.')
    val = float(normalized)
    if math.isnan(val) or math.isinf(val):
        raise ValueError("Value is NaN or Infinity")
    return val

def escape_sql_string(val):
    if val is None:
        return "NULL"
    s = str(val).strip()
    if not s or s.upper() == "NULL":
        return "NULL"
    escaped = s.replace("'", "''")
    return f"'{escaped}'"

def escape_copy_field(val):
    if val is None:
        return "\\N"
    s = str(val).strip()
    if not s or s.upper() == "NULL":
        return "\\N"
    s_escaped = s.replace('\\', '\\\\').replace('\t', '\\t').replace('\n', '\\n').replace('\r', '\\r')
    return s_escaped

def process_csv(input_file, lat_col, lon_col, delimiter):
    # Use utf-8-sig to automatically handle UTF-8 BOM if present
    with open(input_file, 'r', encoding='utf-8-sig', errors='replace') as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        if not reader.fieldnames:
            raise ValueError("CSV file is empty or missing headers")
        
        # Clean any remaining whitespace in fieldnames
        fieldnames = [fn.strip() for fn in reader.fieldnames if fn is not None]
        
        if lat_col not in fieldnames or lon_col not in fieldnames:
            raise ValueError(f"Latitude column '{lat_col}' or Longitude column '{lon_col}' not found in CSV headers: {fieldnames}")
        
        for row_num, raw_row in enumerate(reader, start=2):
            # Strip whitespace keys/values in row dict
            row = {str(k).strip(): v for k, v in raw_row.items() if k is not None}
            
            lat_raw = row.get(lat_col)
            lon_raw = row.get(lon_col)
            
            if lat_raw is None or not str(lat_raw).strip():
                yield row, False, f"Row {row_num}: Missing latitude value", None, None, fieldnames
                continue
            if lon_raw is None or not str(lon_raw).strip():
                yield row, False, f"Row {row_num}: Missing longitude value", None, None, fieldnames
                continue
            
            try:
                lat_val = parse_float(lat_raw)
            except ValueError as e:
                yield row, False, f"Row {row_num}: Invalid latitude '{lat_raw}': {e}", None, None, fieldnames
                continue
                
            try:
                lon_val = parse_float(lon_raw)
            except ValueError as e:
                yield row, False, f"Row {row_num}: Invalid longitude '{lon_raw}': {e}", None, None, fieldnames
                continue
                
            if not (-90.0 <= lat_val <= 90.0):
                yield row, False, f"Row {row_num}: Latitude {lat_val} out of range [-90, 90]", None, None, fieldnames
                continue
            if not (-180.0 <= lon_val <= 180.0):
                yield row, False, f"Row {row_num}: Longitude {lon_val} out of range [-180, 180]", None, None, fieldnames
                continue
                
            yield row, True, "", lat_val, lon_val, fieldnames

def main():
    parser = argparse.ArgumentParser(description="Convert CSV with lat/lon to PostgreSQL SQL (INSERT or COPY) with PostGIS geometries.")
    parser.add_argument("--input", required=True, help="Path to input CSV file")
    parser.add_argument("--table", default="locations", help="Target table name")
    parser.add_argument("--mode", choices=["insert", "copy"], default="insert", help="Output SQL mode: insert or copy")
    parser.add_argument("--lat-col", default="lat", help="Name of latitude column")
    parser.add_argument("--lon-col", default="lon", help="Name of longitude column")
    parser.add_argument("--delimiter", default=",", help="CSV delimiter")
    parser.add_argument("--rejects", help="Path to output CSV for rejected rows")
    parser.add_argument("--output", help="Path to output SQL file")
    parser.add_argument("--dry-run", action="store_true", help="Print summary without writing output")
    parser.add_argument("--on-conflict", help="Optional ON CONFLICT clause for INSERT mode (e.g. 'DO NOTHING')")
    
    args = parser.parse_args()
    
    try:
        table_name = validate_table_name(args.table)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    
    total_read = 0
    total_valid = 0
    total_rejected = 0
    
    sql_lines = []
    reject_rows = []
    fieldnames = None
    copy_rows = []
    
    try:
        for row, is_valid, reason, lat_val, lon_val, fnames in process_csv(
            args.input, args.lat_col, args.lon_col, args.delimiter
        ):
            total_read += 1
            if fieldnames is None:
                fieldnames = fnames
                
            if is_valid:
                total_valid += 1
                if args.mode == "insert":
                    cols = [f'"{col}"' for col in fieldnames] + ['"geom"']
                    vals = []
                    for col in fieldnames:
                        val = row.get(col)
                        if col == args.lat_col:
                            vals.append(str(lat_val))
                        elif col == args.lon_col:
                            vals.append(str(lon_val))
                        else:
                            vals.append(escape_sql_string(val))
                    geom_val = f"ST_SetSRID(ST_MakePoint({lon_val}, {lat_val}), 4326)"
                    vals.append(geom_val)
                    
                    stmt = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({', '.join(vals)})"
                    if args.on_conflict:
                        stmt += f" ON CONFLICT {args.on_conflict}"
                    stmt += ";"
                    sql_lines.append(stmt)
                    
                elif args.mode == "copy":
                    row_vals = []
                    for col in fieldnames:
                        val = row.get(col)
                        if col == args.lat_col:
                            row_vals.append(str(lat_val))
                        elif col == args.lon_col:
                            row_vals.append(str(lon_val))
                        else:
                            row_vals.append(escape_copy_field(val))
                    geom_wkt = f"POINT({lon_val} {lat_val})"
                    row_vals.append(geom_wkt)
                    copy_rows.append("\t".join(row_vals))
            else:
                total_rejected += 1
                rej_row = dict(row)
                rej_row["reject_reason"] = reason
                reject_rows.append(rej_row)
                
    except Exception as e:
        print(f"Error processing CSV: {e}", file=sys.stderr)
        sys.exit(1)
        
    if args.mode == "copy" and total_valid > 0 and fieldnames:
        cols = [f'"{col}"' for col in fieldnames] + ['"geom"']
        copy_header = f"COPY {table_name} ({', '.join(cols)}) FROM STDIN;\n"
        copy_body = "\n".join(copy_rows) + "\n\\.\n"
        sql_output_content = copy_header + copy_body
    else:
        sql_output_content = "\n".join(sql_lines) + ("\n" if sql_lines else "")
        
    if args.rejects and reject_rows:
        reject_dir = os.path.dirname(args.rejects)
        if reject_dir:
            os.makedirs(reject_dir, exist_ok=True)
        with open(args.rejects, 'w', encoding='utf-8', newline='') as rf:
            writer = csv.DictWriter(rf, fieldnames=fieldnames + ["reject_reason"])
            writer.writeheader()
            for r in reject_rows:
                writer.writerow(r)
                
    if args.dry_run:
        print(f"--- DRY RUN SUMMARY ---")
        print(f"Total read: {total_read}")
        print(f"Valid rows: {total_valid}")
        print(f"Rejected rows: {total_rejected}")
        if args.rejects:
            print(f"Rejects saved to: {args.rejects}")
    else:
        if args.output:
            out_dir = os.path.dirname(args.output)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            with open(args.output, 'w', encoding='utf-8') as out_f:
                out_f.write(sql_output_content)
            print(f"Successfully wrote {total_valid} statements to {args.output}")
        else:
            sys.stdout.write(sql_output_content)
            
        print(f"Summary: Read={total_read}, Valid={total_valid}, Rejected={total_rejected}", file=sys.stderr)

if __name__ == "__main__":
    main()
