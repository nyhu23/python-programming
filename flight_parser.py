
#Student Name: Nithya Santhosh
#Student ID: 241ADB038

import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime
from typing import List, Dict, Tuple, Any

# GLOBAL SETTINGS
DATEFMT = "%Y-%m-%d %H:%M"  # expected datetime format

# Validation regex patterns
RE_FLIGHT_ID = re.compile(r"^[A-Za-z0-9]{2,8}$")
RE_AIRPORT = re.compile(r"^[A-Z]{3}$")

# Parse command-line arguments
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Flight schedule parser and query tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python %(prog)s -i flights.csv
  python %(prog)s -d csv_folder/ -o mydb.json
  python %(prog)s -j db.json -q queries.json
        """
    )
    group = parser.add_mutually_exclusive_group(required=False)

    group.add_argument("-i", "--input", help="Parse a single CSV file")
    group.add_argument("-d", "--dir", help="Parse all .csv files in a folder")
    group.add_argument("-j", "--jsondb", help="Load existing JSON database instead of CSV")

    parser.add_argument("-o", "--output", default="db.json", 
                       help="Path to output JSON DB (default: %(default)s)")
    parser.add_argument("-q", "--query", help="Run query JSON file on the DB")

    # Student details used in output file naming
    parser.add_argument("--studentid", default="241ADB038", help="Your student ID")
    parser.add_argument("--name", default="Nithya", help="Your first name")
    parser.add_argument("--lastname", default="Santhosh", help="Your last name")

    return parser.parse_args()

# CSV PARSING AND VALIDATION
def parse_csv_file(path: str, start_line: int = 1) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """Parse CSV file and return (valid rows, error lines, last line number)."""
    
    if not os.path.exists(path):
        raise FileNotFoundError(f"CSV file not found: {path}")

    valid = []
    errors = []
    line_no = start_line - 1

    try:
        with open(path, newline='', encoding='utf-8') as fh:
            reader = csv.reader(fh)
            for raw in reader:
                line_no += 1

                # Skip empty lines
                if len(raw) == 0 or (len(raw) == 1 and raw[0].strip() == ""):
                    continue

                line_text = ",".join(raw).strip()

                # Skip comment lines but record them
                if line_text.startswith("#"):
                    errors.append(f"Line {line_no}: {line_text} → comment line ignored")
                    continue

                if len(raw) != 6:
                    errors.append(f"Line {line_no}: {line_text} → expected 6 fields, got {len(raw)}")
                    continue

                flight = {
                    'flight_id': raw[0].strip(),
                    'origin': raw[1].strip().upper(),
                    'destination': raw[2].strip().upper(),
                    'departure_datetime': raw[3].strip(),
                    'arrival_datetime': raw[4].strip(),
                    'price': raw[5].strip(),
                }

                # Validate
                valid_flag, reasons = validate_row(flight)
                if valid_flag:
                    # Convert price to numeric
                    flight['price'] = float(flight['price'])
                    valid.append(flight)
                else:
                    errors.append(f"Line {line_no}: {line_text} → {', '.join(reasons)}")

        return valid, errors, line_no
        
    except Exception as e:
        raise Exception(f"Error parsing {path}: {str(e)}")

# Row validation
def validate_row(row: Dict[str, str]) -> Tuple[bool, List[str]]:
    reasons = []

    # flight_id validation
    fid = row.get('flight_id', '')
    if not fid:
        reasons.append("missing flight_id")
    elif not RE_FLIGHT_ID.match(fid):
        if len(fid) < 2:
            reasons.append("flight_id too short (min 2 characters)")
        elif len(fid) > 8:
            reasons.append("flight_id too long (max 8 characters)")
        else:
            reasons.append("flight_id contains invalid characters")

    # origin and destination validation
    for field in ('origin', 'destination'):
        val = row.get(field, '')
        if not val:
            reasons.append(f"missing {field}")
        elif not RE_AIRPORT.match(val):
            reasons.append(f"invalid {field} code (must be 3 uppercase letters)")

    # datetime validation
    dep_str = row.get('departure_datetime', '')
    arr_str = row.get('arrival_datetime', '')
    
    dep_dt = None
    arr_dt = None
    
    try:
        dep_dt = datetime.strptime(dep_str, DATEFMT)
    except (ValueError, TypeError):
        reasons.append("invalid departure datetime format (expected YYYY-MM-DD HH:MM)")

    try:
        arr_dt = datetime.strptime(arr_str, DATEFMT)
    except (ValueError, TypeError):
        reasons.append("invalid arrival datetime format (expected YYYY-MM-DD HH:MM)")

    if dep_dt and arr_dt and arr_dt <= dep_dt:
        reasons.append("arrival must be after departure")

    # price validation
    price_str = row.get('price', '')
    try:
        price_val = float(price_str)
        if price_val <= 0:
            reasons.append("price must be positive")
    except (ValueError, TypeError):
        reasons.append("invalid price format")

    return (len(reasons) == 0), reasons

# DATABASE LOADING
def load_json_db(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"JSON database not found: {path}")
    
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if not isinstance(data, list):
        raise ValueError("JSON database must be an array of flight objects")
    
    return data


def save_json_db(flights: List[Dict[str, Any]], path: str):
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else '.', exist_ok=True)
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(flights, f, indent=2, ensure_ascii=False)


def write_errors(errors: List[str], path: str = 'errors.txt'):
    with open(path, 'w', encoding='utf-8') as f:
        for e in errors:
            f.write(e + "\n")

# DIRECTORY PROCESSING
def process_directory(directory: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Process all CSV files in a directory"""
    if not os.path.exists(directory):
        raise FileNotFoundError(f"Directory not found: {directory}")
    
    all_valid = []
    all_errors = []
    current_line = 0
    
    csv_files = [f for f in os.listdir(directory) 
                if f.lower().endswith('.csv') and os.path.isfile(os.path.join(directory, f))]
    
    if not csv_files:
        raise ValueError(f"No CSV files found in directory: {directory}")
    
    for csv_file in sorted(csv_files):
        file_path = os.path.join(directory, csv_file)
        try:
            valid, errors, last_line = parse_csv_file(file_path, current_line + 1)
            all_valid.extend(valid)
            all_errors.extend(errors)
            current_line = last_line
            print(f"Processed {csv_file}: {len(valid)} valid, {len(errors)} errors")
        except Exception as e:
            all_errors.append(f"Error processing {csv_file}: {str(e)}")
    
    return all_valid, all_errors

# QUERY PROCESSING
def match_flight(flight: Dict[str, Any], query: Dict[str, Any]) -> bool:
    """Return True if a flight matches all given query fields."""

    # Exact match fields
    for key in ('flight_id', 'origin', 'destination'):
        if key in query and str(flight.get(key)) != str(query[key]):
            return False

    # departure >= query
    if 'departure_datetime' in query:
        try:
            query_dt = datetime.strptime(query['departure_datetime'], DATEFMT)
            flight_dt = datetime.strptime(flight['departure_datetime'], DATEFMT)
            if flight_dt < query_dt:
                return False
        except (ValueError, TypeError):
            return False

    # arrival <= query
    if 'arrival_datetime' in query:
        try:
            query_dt = datetime.strptime(query['arrival_datetime'], DATEFMT)
            flight_dt = datetime.strptime(flight['arrival_datetime'], DATEFMT)
            if flight_dt > query_dt:
                return False
        except (ValueError, TypeError):
            return False

    # price <= query
    if 'price' in query:
        try:
            if float(flight['price']) > float(query['price']):
                return False
        except (ValueError, TypeError):
            return False

    return True


def run_queries(db: List[Dict[str, Any]], queries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    results = []
    for i, q in enumerate(queries):
        matches = [f for f in db if match_flight(f, q)]
        results.append({"query": q, "matches": matches})
    return results


def load_queries(query_path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(query_path):
        raise FileNotFoundError(f"Query file not found: {query_path}")
    
    with open(query_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if isinstance(data, dict):
        return [data]
    elif isinstance(data, list):
        return data
    else:
        raise ValueError("Query file must contain an object or array of objects")

# RESPONSE FILE NAME GENERATOR
def make_response_filename(studentid: str, name: str, lastname: str) -> str:
    timestamp = datetime.now().strftime('%Y%m%d_%H%M')
    safe = lambda s: re.sub(r"[^A-Za-z0-9_-]", "_", str(s))
    return f"response_{safe(studentid)}_{safe(name)}_{safe(lastname)}_{timestamp}.json"

# MAIN PROGRAM
def main():
    args = parse_args()

    output_json = args.output
    errors = []
    db = []

    try:
        # Load database
        if args.jsondb:
            print(f"Loading JSON database: {args.jsondb}")
            db = load_json_db(args.jsondb)
        else:
            if args.input:
                print(f"Parsing CSV file: {args.input}")
                db, errors, _ = parse_csv_file(args.input)
            elif args.dir:
                print(f"Parsing CSV files in directory: {args.dir}")
                db, errors = process_directory(args.dir)
            else:
                print("Error: No input provided. Use -i, -d, or -j. See --help for usage.")
                sys.exit(1)

            # Save parsed DB and errors
            save_json_db(db, output_json)
            write_errors(errors)
            print(f"Saved {len(db)} valid flights to: {output_json}")
            print(f"Saved {len(errors)} error messages to: errors.txt")

        # Process queries if requested
        if args.query:
            print(f"Executing queries from: {args.query}")
            queries = load_queries(args.query)
            responses = run_queries(db, queries)
            
            response_file = make_response_filename(args.studentid, args.name, args.lastname)
            save_json_db(responses, response_file)
            print(f"Query results saved to: {response_file}")
            
            # Print query summary
            for i, result in enumerate(responses):
                print(f"  Query {i+1}: {len(result['matches'])} matches")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
