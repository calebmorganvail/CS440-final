import configparser
import sys
from pathlib import Path

import duckdb

BUCKET = "cs440-final-project-data"
REGION = "us-east-2"        # <- change to your bucket's region
PROFILE = "specmine"        # AWS CLI profile created with `aws configure --profile specmine`


def load_credentials(profile):
    """Read keys from ~/.aws/credentials (same file the AWS CLI writes)."""
    cfg = configparser.RawConfigParser()
    cfg.read(Path.home() / ".aws" / "credentials")
    if profile not in cfg:
        sys.exit(f"AWS profile '{profile}' not found in ~/.aws/credentials. "
                 f"Run: aws configure --profile {profile}")
    section = cfg[profile]
    return (section["aws_access_key_id"],
            section["aws_secret_access_key"],
            section.get("aws_session_token"))


def connect():
    key_id, secret, token = load_credentials(PROFILE)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    token_clause = f", SESSION_TOKEN '{token}'" if token else ""
    con.execute(f"""
        CREATE SECRET specmine_s3 (
            TYPE s3,
            PROVIDER config,
            KEY_ID '{key_id}',
            SECRET '{secret}',
            REGION '{REGION}'{token_clause}
        )
    """)
    return con


def path(table):
    return f"s3://{BUCKET}/parquet/{table}/{table}.parquet"

# Row counts stated in the dataset README; None = no published count
EXPECTED = {
    "spec_files": 470_795,
    "spec_file_commits": 780_335,
    "spec_content_features": None,
    "spec_links": 2_421_323,
    "kiro_files": 98_574,
    "openspec_artifact_files": 266_230,
    "openspec_code_refs": None,
    "pull_requests": 5_992,
    "pr_files": None,
    "repo_trees": None,
    "specs_text": 470_795,
}

def main():
    con = connect()
    failures = 0

    print("1) Row counts for all tables")
    for table, expected in EXPECTED.items():
        try:
            n = con.execute(f"SELECT count(*) FROM '{path(table)}'").fetchone()[0]
        except Exception as e:
            print(f"  FAIL  {table}: {e}")
            failures += 1
            continue
        if expected is None:
            print(f"  ok    {table:26s} {n:>12,}")
        elif n == expected:
            print(f"  PASS  {table:26s} {n:>12,}  (matches README)")
        else:
            print(f"  FAIL  {table:26s} {n:>12,}  (README says {expected:,})")
            failures += 1

    print("\n2) Join across tables (spec_files -> specs_text)")
    try:
        matched = con.execute(f"""
            SELECT count(*)
            FROM '{path("spec_files")}' f
            JOIN '{path("specs_text")}' s USING (file_url_sha16)
        """).fetchone()[0]
        status = "PASS" if matched == EXPECTED["spec_files"] else "FAIL"
        failures += status == "FAIL"
        print(f"  {status}  matched {matched:,} rows")
    except Exception as e:
        print(f"  FAIL  {e}")
        failures += 1

    print("\n3) Sample query (README's flagship example)")
    try:
        df = con.execute(f"""
            SELECT tool, COUNT(*) AS cochange_prs
            FROM '{path("pull_requests")}'
            WHERE touches_code = 1
            GROUP BY tool ORDER BY cochange_prs DESC
        """).df()
        print(df.to_string(index=False))
    except Exception as e:
        print(f"  FAIL  {e}")
        failures += 1

    print("\nAll checks passed." if failures == 0 else f"\n{failures} check(s) failed.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()