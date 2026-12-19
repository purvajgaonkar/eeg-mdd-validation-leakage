import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import threading
import time
import requests

API_URL = "https://api.figshare.com/v2/articles/4244171/files?page_size=200"
DOWNLOAD_API = "https://api.figshare.com/v2/file/download/{file_id}"
HEADERS = {"User-Agent": "curl/8.0", "Accept": "*/*"}

_thread_local = threading.local()
_redirect_sem = threading.Semaphore(2)


def get_session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        sess = requests.Session()
        sess.headers.update(HEADERS)
        _thread_local.session = sess
    return _thread_local.session


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def download_and_verify_one(file_info: dict, data_dir: Path) -> dict:
    name = file_info["name"]
    file_id = file_info["id"]
    url = DOWNLOAD_API.format(file_id=file_id)
    expected_size = int(file_info["size"])
    expected_md5 = (file_info.get("computed_md5") or file_info.get("supplied_md5") or "").strip().lower()
    computed_md5_present = bool(file_info.get("computed_md5"))
    dest = data_dir / name

    if dest.exists() and dest.stat().st_size == expected_size:
        actual_md5 = file_md5(dest)
        if not expected_md5 or actual_md5 == expected_md5:
            return {
                "name": name,
                "status": "verified_existing",
                "size": expected_size,
                "md5": actual_md5,
                "md5_match": True,
            }

    tmp = dest.with_suffix(".edf.part")
    sess = get_session()
    last_err = None
    for attempt in range(3):
        try:
            _redirect_sem.acquire()
            try:
                resp = sess.get(url, stream=True, timeout=(20, 180))
            finally:
                _redirect_sem.release()

            with resp:
                if resp.status_code == 404:
                    return {
                        "name": name,
                        "status": "http_404_unavailable",
                        "http_status": 404,
                        "computed_md5_present": computed_md5_present,
                        "error": "404 Not Found on Figshare",
                    }
                resp.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in resp.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            fh.write(chunk)

            actual_size = tmp.stat().st_size
            actual_md5 = file_md5(tmp)
            if actual_size != expected_size:
                tmp.unlink(missing_ok=True)
                last_err = f"size_mismatch expected={expected_size} actual={actual_size}"
                time.sleep(1.0)
                continue
            if expected_md5 and actual_md5 != expected_md5:
                tmp.unlink(missing_ok=True)
                last_err = f"md5_mismatch expected={expected_md5} actual={actual_md5}"
                time.sleep(1.0)
                continue
            tmp.replace(dest)
            return {
                "name": name,
                "status": "downloaded_and_verified",
                "size": actual_size,
                "md5": actual_md5,
                "md5_match": True,
            }
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            last_err = str(exc)
            time.sleep(1.5 * (attempt + 1))

    return {"name": name, "status": "failed", "error": last_err}


def main():
    parser = argparse.ArgumentParser(description="Download and MD5-verify Mumtaz EC EEG recordings from Figshare 4244171.")
    default_data = Path(__file__).resolve().parents[2] / "experiment" / "data"
    if not default_data.exists():
        default_data = Path(__file__).resolve().parents[1] / "data"
    parser.add_argument("--data-dir", type=Path, default=default_data)
    parser.add_argument(
        "--log-path",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "logs" / "download_log.json",
    )
    args = parser.parse_args()

    args.data_dir.mkdir(parents=True, exist_ok=True)
    args.log_path.parent.mkdir(parents=True, exist_ok=True)
    for part in args.data_dir.glob("*.part"):
        part.unlink(missing_ok=True)

    article_resp = requests.get("https://api.figshare.com/v2/articles/4244171", headers=HEADERS, timeout=30)
    article_resp.raise_for_status()
    article_meta = article_resp.json()

    resp = requests.get(API_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    all_files = resp.json()

    ec_files = [
        f
        for f in all_files
        if f["name"].lower().endswith(".edf")
        and re.search(r"^(MDD|H)\s+S\d+\s+EC\.edf$", f["name"], re.IGNORECASE)
    ]
    ec_files.sort(key=lambda x: x["name"])

    print(f"Found {len(ec_files)} Eyes-Closed .edf files in Figshare article 4244171.", flush=True)

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(download_and_verify_one, f, args.data_dir) for f in ec_files]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            results.append(res)
            print(f"  [{len(results)}/{len(ec_files)}] {res['name']}: {res['status']}", flush=True)

    results.sort(key=lambda x: x["name"])
    ok_statuses = {"verified_existing", "downloaded_and_verified"}
    mdd_ok = [r for r in results if r["name"].startswith("MDD") and r["status"] in ok_statuses]
    hc_ok = [r for r in results if r["name"].startswith("H ") and r["status"] in ok_statuses]
    unavailable_404 = [r for r in results if r["status"] == "http_404_unavailable"]
    other_bad = [r for r in results if r["status"] not in ok_statuses and r["status"] != "http_404_unavailable"]

    summary = {
        "figshare_article_id": 4244171,
        "doi": article_meta.get("doi"),
        "api_license": article_meta.get("license"),
        "total_ec_listed": len(ec_files),
        "mdd_files_verified": len(mdd_ok),
        "hc_files_verified": len(hc_ok),
        "total_verified": len(mdd_ok) + len(hc_ok),
        "http_404_unavailable_count": len(unavailable_404),
        "http_404_unavailable_files": unavailable_404,
        "other_failures": other_bad,
        "verified_files": [r for r in results if r["status"] in ok_statuses],
    }
    args.log_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"Verified {summary['total_verified']} files ({summary['mdd_files_verified']} MDD, "
        f"{summary['hc_files_verified']} HC). Unavailable (HTTP 404): {summary['http_404_unavailable_count']}. "
        f"Log -> {args.log_path}",
        flush=True,
    )


if __name__ == "__main__":
    main()
