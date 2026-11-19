# Data Access Setup

This guide gets you set up to query our project dataset (**SpecMine**) directly from an S3 bucket using DuckDB. You do **not** need to download the dataset. DuckDB reads only the columns and rows a query needs, straight from S3.

Instructions are given for **Windows**, **macOS**, and **Linux**. Follow the sections for your operating system.

**What you'll do:**

1. Get your credentials from Jonah
2. Install the AWS CLI
3. Save your credentials in an AWS profile
4. Set up Python and DuckDB
5. Run the test script to confirm everything works

---

## 0. Before you start

You need:

- **Python 3.9 or newer.** Check with `python --version` (Windows) or `python3 --version` (macOS/Linux). Download from <https://www.python.org/downloads/> if needed.
- **Git** and a clone of this repository.
- A terminal:
  - **Windows:** Git Bash (installed with Git for Windows, <https://git-scm.com/download/win>). PowerShell also works, and differences are noted below.
  - **macOS:** Terminal (or the terminal inside VS Code).
  - **Linux:** any terminal.

---

## 1. Get your credentials from Jonah

**Your AWS credentials are provided by Jonah.** You do not need to create an AWS account or sign up for a free trial.

Message Jonah directly (not in a public channel or the repo) to request your credentials. You will receive four things:

| Item | Example format |
|---|---|
| Access Key ID | `AKIA...` (20 characters) |
| Secret Access Key | a long random string (40 characters) |
| AWS region | e.g. `us-west-2` |
| Bucket name | `cs440-final-project-data` |

Your account is **read-only** and limited to the `parquet/` folder of the bucket. You can query the data, but you cannot change or delete anything.

### Keep your credentials safe

- **Never commit them to Git**, paste them into code, or post them in Slack/Discord/issues.
- Your keys belong in one place only: the AWS profile on your own computer (Section 3).
- If you think your keys were exposed (e.g. you accidentally committed them), tell Jonah immediately so he can deactivate them and issue new ones.

---

## 2. Install the AWS CLI

The AWS CLI is used once, to save your credentials. Official docs: <https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html>

### Windows

In PowerShell or Command Prompt:

```
winget install Amazon.AWSCLI
```

If `winget` isn't available, download and run the installer: <https://awscli.amazonaws.com/AWSCLIV2.msi>

**Close and reopen your terminal (and fully restart VS Code if you use it)** so it picks up the new command.

### macOS

With Homebrew:

```bash
brew install awscli
```

Or use the official installer package: <https://awscli.amazonaws.com/AWSCLIV2.pkg> (double-click to install).

### Linux

```bash
# x86_64 machines
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"

# ARM machines (check with: uname -m  -> aarch64 means ARM)
# curl "https://awscli.amazonaws.com/awscli-exe-linux-aarch64.zip" -o "awscliv2.zip"

unzip awscliv2.zip
sudo ./aws/install
```

If `unzip` isn't found: `sudo apt install unzip` (Debian/Ubuntu) or `sudo dnf install unzip` (Fedora/RHEL).

### Verify the install (all systems)

```bash
aws --version
```

You should see something like `aws-cli/2.x.x ...`.

### Common errors

| Problem | Fix |
|---|---|
| `aws: command not found` right after installing | Close and reopen your terminal. Terminals only read your PATH when they start. |
| Works in a normal terminal but not in VS Code | Fully close **all** VS Code windows, then reopen. If that fails, sign out of Windows or reboot. |
| Windows Git Bash still can't find it | Add it to your path: `echo 'export PATH="$PATH:/c/Program Files/Amazon/AWSCLIV2"' >> ~/.bashrc` then `source ~/.bashrc` |
| Linux `./aws/install` says it's already installed | Run `sudo ./aws/install --update` |

You can skip troubleshooting the CLI inside VS Code if needed. You only need `aws` to run the one-time `aws configure` command in Section 3 from any terminal where it works. The Python script reads the saved credentials file directly.

---

## 3. Save your credentials in an AWS profile

Use a named **profile** called `specmine`. The test script expects exactly this name, and it keeps these credentials separate from any other AWS work you do.

```bash
aws configure --profile specmine
```

You'll be prompted for four values:

```
AWS Access Key ID [None]:      <paste your Access Key ID>
AWS Secret Access Key [None]:  <paste your Secret Access Key>
Default region name [None]:    <the region Jonah gave you, e.g. us-west-2>
Default output format [None]:  json
```

This works the same on Windows, macOS, and Linux.

### Where your credentials are stored

The CLI writes two plain-text files in a hidden `.aws` folder in your home directory:

| OS | Location |
|---|---|
| Windows | `C:\Users\<you>\.aws\credentials` and `...\config` |
| macOS | `/Users/<you>/.aws/credentials` and `.../config` |
| Linux | `/home/<you>/.aws/credentials` and `.../config` |

These files are outside the repository, so they can't be committed by accident. If you'd rather not use `aws configure`, you can create `credentials` by hand:

```ini
[specmine]
aws_access_key_id = YOUR_ACCESS_KEY_ID
aws_secret_access_key = YOUR_SECRET_ACCESS_KEY
```

The profile header must be exactly `[specmine]`.

### Verify your credentials

```bash
aws sts get-caller-identity --profile specmine
```

This should print your IAM user's ARN. Then list the data folders:

```bash
aws s3 ls s3://cs440-final-project-data/parquet/ --profile specmine
```

You should see eleven folders (`spec_files/`, `spec_file_commits/`, `pull_requests/`, and so on).

### Common errors

| Error | Meaning / fix |
|---|---|
| `InvalidAccessKeyId` | The Access Key ID was mistyped or has been deactivated. Re-enter it, or ask Jonah. |
| `SignatureDoesNotMatch` | The Secret Access Key was mistyped. Look for missing characters or extra spaces/newlines from copy-paste. Re-run `aws configure --profile specmine`. |
| `AccessDenied` when listing `s3://cs440-final-project-data/` (the bucket root) | **Expected.** Your access covers only the `parquet/` folder. Always include `parquet/` in the path. |
| `AccessDenied` on `.../parquet/` | Tell Jonah. Your user may be missing the read-only policy. |
| `The config profile (specmine) could not be found` | The profile name doesn't match. Re-run `aws configure --profile specmine` and check spelling. |
| `RequestTimeTooSkewed` | Your computer's clock is off by more than a few minutes. Enable automatic date/time sync in your OS settings. |
| `Unable to locate credentials` | You ran a command without `--profile specmine`, or the profile wasn't saved. |

---

## 4. Set up Python and DuckDB

Use a **virtual environment** so project libraries stay separate from the rest of your system. Run these commands from the root of the cloned repository.

### Create the virtual environment

**Windows (Git Bash):**

```bash
python -m venv venv
source venv/Scripts/activate
```

**Windows (PowerShell):**

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

Your prompt should now start with `(venv)`. **Re-activate the environment (the `source ...` or `Activate.ps1` line) every time you open a new terminal.**

### Install the libraries

With the environment active:

```bash
python -m pip install -r requirements.txt
```

If the repo has no `requirements.txt` yet, install directly:

```bash
python -m pip install duckdb pandas
```

- **DuckDB** (<https://pypi.org/project/duckdb/>) is the query engine that reads the Parquet files from S3.
- **pandas** (<https://pypi.org/project/pandas/>) is used to display query results as tables.

Verify it worked:

```bash
python -c "import duckdb; print(duckdb.__version__)"
```

### Common errors

| Error | Fix |
|---|---|
| `python: command not found` (macOS/Linux) | Use `python3` instead of `python` outside the venv. Inside an active venv, `python` works. |
| `python` opens the Microsoft Store (Windows) | Install Python from python.org and tick "Add python.exe to PATH", or try `py -m venv venv`. |
| `Activate.ps1 cannot be loaded because running scripts is disabled` (PowerShell) | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then retry. Or use Git Bash. |
| `ensurepip is not available` / `venv` fails on Ubuntu/Debian | `sudo apt install python3-venv python3-pip` |
| `externally-managed-environment` error from pip (macOS Homebrew Python, newer Linux) | You're installing outside a venv. Create and activate the venv first, as above. Don't use `--break-system-packages`. |
| `ModuleNotFoundError: No module named 'duckdb'` | The venv isn't active, or you installed into a different Python. Activate the venv and run `python -m pip install duckdb`. In VS Code, select the venv's interpreter (Ctrl/Cmd+Shift+P, then "Python: Select Interpreter"). |
| `ModuleNotFoundError: No module named 'pandas'` | `python -m pip install pandas` |
| pip can't download packages (SSL or proxy errors) | You may be on a restricted network (campus/work). Try a different network, or ask the group. |

---

## 5. Run the test script

The script `test_s3_connection.py` connects to the bucket and runs checks against all eleven tables. Run it from the repo root with your venv active (adjust the path if the script lives elsewhere in the repo):

```bash
python pipeline-tests/test_s3_connection.py
```

### Before you run it: check the config at the top of the script

```python
BUCKET = "cs440-final-project-data"
REGION = "us-west-2"        # must match the bucket's region (ask Jonah)
PROFILE = "specmine"        # must match the profile name from Section 3
```

### What the test does

1. Counts the rows in all 11 tables and compares them with the counts published by the dataset authors.
2. Joins `spec_files` to `specs_text` to check that cross-table queries work.
3. Runs a sample query (pull requests that touch code, grouped by tool).

### Expected output

```
1) Row counts for all tables
  PASS  spec_files                      470,795  (matches README)
  PASS  spec_file_commits               780,335  (matches README)
  ok    spec_content_features           468,307
  ...
2) Join across tables (spec_files -> specs_text)
  PASS  matched 470,795 rows
3) Sample query (README's flagship example)
  ...
All checks passed.
```

The first run may take a little longer because DuckDB downloads its `httpfs` extension (stored in a `.duckdb` folder in your home directory). After that, runs are fast.

### Common errors

| Error | Fix |
|---|---|
| `AWS profile 'specmine' not found in ~/.aws/credentials` | Complete Section 3. Check that the file exists and the header is exactly `[specmine]`. |
| `HTTP 403` / `AccessDenied` | Wrong keys, or your user lacks permission. Re-check Section 3, then contact Jonah. |
| `HTTP 301` or a region-related error | `REGION` in the script doesn't match the bucket's region. |
| `HTTP 400` / `InvalidAccessKeyId` / `SignatureDoesNotMatch` | Keys mistyped. Re-run `aws configure --profile specmine`. |
| `IO Error: Extension ... could not be loaded: An Application Control policy has blocked this file` (Windows) | Windows security is blocking a DuckDB extension. The script is written to need only `httpfs`. If `httpfs` itself is blocked, you may be on a managed (school/work) laptop or have Smart App Control on. Don't disable security features. Use WSL, a Linux/macOS machine, or Google Colab instead, and tell Jonah. |
| `IO Error: Failed to download extension` / can't `INSTALL httpfs` | DuckDB couldn't reach its extension server. Check your internet/VPN/proxy and retry. |
| `Connection error` / timeouts | Check your internet connection and any VPN/firewall blocking `s3.amazonaws.com`. |
| `FAIL ... (README says N)` for a row count | Tell Jonah. The data may have been changed or an upload may be incomplete. |
| `ModuleNotFoundError` | The venv isn't active. See Section 4. |
| macOS: `SSL: CERTIFICATE_VERIFY_FAILED` | Run `/Applications/Python\ 3.x/Install\ Certificates.command` (use your Python version) for python.org installs. |

---

## 6. Writing your own queries

Once the test passes, reuse its helper functions so you don't need to think about S3 paths. Create a new file next to `test_s3_connection.py`:

```python
from test_s3_connection import connect, path

con = connect()

df = con.execute(f"""
    SELECT spec_tool, COUNT(*) AS n
    FROM '{path("specs_text")}'
    GROUP BY spec_tool
    ORDER BY n DESC
""").df()

print(df)
```

### Tables available

All tables live at `s3://cs440-final-project-data/parquet/<table>/<table>.parquet`:

| Table | Contents |
|---|---|
| `spec_files` | Broad-census spec files (repo metadata, provenance, tool attribution) |
| `spec_file_commits` | Per-file commit history |
| `spec_content_features` | 39 structural features per spec |
| `spec_links` | Traceability index (typed references) |
| `kiro_files` | Kiro requirements/design/tasks artifacts (metadata) |
| `openspec_artifact_files` | OpenSpec proposals/designs/task lists (with content) |
| `openspec_code_refs` | OpenSpec task-to-code references |
| `pull_requests` | Spec-touching pull requests (with a `tool` column) |
| `pr_files` | Per-file changesets for those PRs |
| `repo_trees` | Git-tree metadata |
| `specs_text` | Raw Markdown content of every spec (joins to `spec_files` on `file_url_sha16`) |

Column-by-column descriptions are in `DATA_DICTIONARY.md` (in the dataset's original release at <https://zenodo.org/records/22102780>).

### Tips

- **Select only the columns you need.** `specs_text` contains the full text of ~470,000 documents, so `SELECT *` on it is slow and pulls a lot of data over the network. Filter and pick columns, or use `LIMIT` while exploring.
- **Use `LEFT JOIN` from `spec_files`** if you want to keep every spec. `spec_content_features` has slightly fewer rows (468,307) than `spec_files` (470,795).
- **Be mindful of repeated heavy queries.** The bucket is billed to Jonah's AWS account, and data transferred out of AWS has a small cost. Normal use is cheap, but avoid running huge scans in loops.
- **Respect the dataset terms.** The data is licensed CC BY 4.0 and includes public GitHub handles. Keep personal data out of anything you publish beyond aggregate analysis, and cite the dataset (DOI `10.5281/zenodo.22102780`).

---

## 7. Quick troubleshooting checklist

If the test script fails, work down this list:

1. Is the venv active? (`(venv)` in your prompt)
2. Does `python -c "import duckdb"` succeed?
3. Does `aws sts get-caller-identity --profile specmine` succeed?
4. Does `aws s3 ls s3://cs440-final-project-data/parquet/ --profile specmine` list the folders?
5. Do `BUCKET`, `REGION`, and `PROFILE` at the top of the script match Sections 1 and 3?
6. Are you on a network that blocks AWS (VPN, campus, or work firewall)?

If all six pass and it still fails, send Jonah the **full error message** (copy the whole traceback). **Do not include your access keys.**
