import json
import os
import time
import requests
import importlib

try:
    mock_api = importlib.import_module('mock_api')
except ImportError:
    print("Error: mock_api.py not found.")
    exit()

os.makedirs('data/raw', exist_ok=True)
os.makedirs('outputs', exist_ok=True)

def fetch_all(api, per_page=50, sleep=time.sleep):
    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": f"Bearer {token}"}
    
    all_rows = []
    stats = {
        "api_calls": 0, "pages_with_data": 0, "rate_limited_429": 0,
        "timeouts": 0, "simulated_wait_seconds": 0,
        "auth_failure_status": None, "auth_failure_retried": False
    }
    
    page = 1
    while True:
        retries = 0
        while retries < 5:
            try:
                stats["api_calls"] += 1
                resp = api.get(page=page, per_page=per_page, headers=headers)
                
                # --- THE FIX: CHECK THE STATUS CODE FIRST ---
                status_code = getattr(resp, 'status_code', 200)
                
                if status_code == 429:
                    stats["rate_limited_429"] += 1
                    headers_obj = getattr(resp, 'headers', {})
                    # Read Retry-After exactly as a plain dict
                    retry_after = headers_obj.get("Retry-After") if isinstance(headers_obj, dict) else None
                    
                    wait_time = int(retry_after) if retry_after else (2 ** retries)
                    stats["simulated_wait_seconds"] += wait_time
                    sleep(wait_time)
                    retries += 1
                    if retries == 5:
                        raise RuntimeError(f"Max retries exceeded on page {page} due to 429")
                    continue # Retry the same page
                    
                elif status_code in [400, 401]:
                    stats["auth_failure_status"] = status_code
                    stats["auth_failure_retried"] = False
                    raise RuntimeError(f"HTTP {status_code} on page {page}")
                    
                break # Success (Status 200), exit the retry loop
                
            except requests.exceptions.Timeout:
                stats["timeouts"] += 1
                wait_time = 2 ** retries
                stats["simulated_wait_seconds"] += wait_time
                sleep(wait_time)
                retries += 1
                if retries == 5:
                    raise RuntimeError(f"Max retries exceeded on timeout page {page}")
                    
            except Exception as e:
                # Catch other requests exceptions if they are raised directly
                status = getattr(e, 'status_code', None)
                if hasattr(e, 'response') and e.response is not None:
                    status = e.response.status_code
                
                if status == 429:
                    stats["rate_limited_429"] += 1
                    retry_after = None
                    if hasattr(e, 'response') and e.response is not None:
                        headers_obj = e.response.headers
                        retry_after = headers_obj.get("Retry-After") if isinstance(headers_obj, dict) else None
                    
                    wait_time = int(retry_after) if retry_after else (2 ** retries)
                    stats["simulated_wait_seconds"] += wait_time
                    sleep(wait_time)
                    retries += 1
                    if retries == 5: raise RuntimeError("Max retries exceeded on 429")
                    continue
                elif status in [400, 401]:
                    stats["auth_failure_status"] = status
                    stats["auth_failure_retried"] = False
                    raise RuntimeError(f"HTTP {status} on page {page}")
                raise e
                
        # --- PARSE DATA ---
        data = resp.json() if hasattr(resp, 'json') else resp
        
        page_data = []
        if isinstance(data, list):
            page_data = data
        elif isinstance(data, dict):
            for val in data.values():
                if isinstance(val, list):
                    page_data = val
                    break

        if not page_data:
            break # Empty list, stop fetching
            
        stats["pages_with_data"] += 1
        all_rows.extend(page_data)
        page += 1
        
    return all_rows, stats

if __name__ == "__main__":
    print("Fetching tickets...")
    api = mock_api.MockTicketAPI() 
    raw_rows, stats = fetch_all(api)
    
    print(f"Total raw rows collected: {len(raw_rows)}")
    
    unique_tickets = []
    seen_ids = set()
    duplicates = 0
    
    for row in raw_rows:
        if isinstance(row, str):
            try:
                row = json.loads(row)
            except:
                continue
                
        if not isinstance(row, dict):
            continue
            
        tid = row.get("ticket_id")
        if tid in seen_ids:
            duplicates += 1
        else:
            seen_ids.add(tid)
            unique_tickets.append(row)
            
    stats["raw_rows_fetched"] = len(raw_rows)
    stats["unique_tickets"] = len(unique_tickets)
    stats["duplicates_removed"] = duplicates
    
    # --- NEW: TEST AUTH FAILURE (401) ---
    print("Testing auth failure (401)...")
    fresh_api = mock_api.MockTicketAPI()
    try:
        # Call without the Authorization header
        resp = fresh_api.get(page=1, per_page=50) 
        status_code = getattr(resp, 'status_code', 200)
        if status_code == 401:
            stats["auth_failure_status"] = 401
    except Exception as e:
        status = getattr(e, 'status_code', None)
        if hasattr(e, 'response') and e.response is not None:
            status = e.response.status_code
        if status == 401:
            stats["auth_failure_status"] = 401
            
    # We don't retry this one, so auth_failure_retried stays False
    stats["auth_failure_retried"] = False
    # ------------------------------------

    with open('outputs/ingest_report.json', 'w') as f:
        json.dump(stats, f, indent=4)
        
    with open('data/raw/tickets.json', 'w') as f:
        json.dump(unique_tickets, f)
        
    print(f"Ingest complete. Fetched {len(raw_rows)} rows.")