# Add the Windows lab without replacing the presentation

Keep the modular build under `windows-lab/`. This preserves the root README, demo assets, Streamlit entrypoint and original Docker lab. Run the following PowerShell blocks one at a time. Stop on any error.

## 1. Open a new VS Code PowerShell terminal

Leave the original project where it is. Clone the GitHub version into a new sibling directory.

```powershell
$src = "$HOME\RESOLVE-AI"
$dst = "$HOME\resolve-publish"
if (!(Test-Path "$src\backend\ask23.py")) { throw "Check the source folder" }
if (Test-Path $dst) { throw "Choose a fresh destination folder" }
git clone https://github.com/manikanta-nitw/resolve-ai.git "$dst"
if ($LASTEXITCODE) { throw "Clone failed" }
Set-Location $dst
git switch -c add-windows-lab
if ($LASTEXITCODE) { throw "Branch creation failed" }
```

## 2. Copy source files only

The first pass copies application code, SQL, tests and selected build files. Generated CSVs, trained models, private data, local environments, caches and secrets are excluded. Check that any custom support files are accounted for before committing.

```powershell
$lab = Join-Path $dst "windows-lab"
if (Test-Path $lab) { throw "windows-lab already exists" }
New-Item -ItemType Directory -Path $lab | Out-Null
foreach ($folder in "agents","backend","database","frontend","ml","simulator","tests") {
    $dir = Join-Path $src $folder
    if (!(Test-Path $dir)) { throw "Missing $dir" }
    Get-ChildItem -LiteralPath $dir -Recurse -File | Where-Object {
        $_.Extension -in ".py",".sql",".js",".ts",".css",".html" -and
        $_.FullName -notmatch '[\\/](node_modules|__pycache__|\.venv|\.git|dist|build)[\\/]' -and
        $_.Name -notmatch '(?i)secret|credential|private.key'
    } | ForEach-Object {
        $relative = $_.FullName.Substring($src.Length + 1)
        $target = Join-Path $lab $relative
        New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination $target -ErrorAction Stop
    }
}
foreach ($file in "requirements.txt","compose.yaml","compose.yml","docker-compose.yml","docker-compose.yaml","Dockerfile") {
    if (Test-Path "$src\$file") { Copy-Item -LiteralPath "$src\$file" -Destination $lab }
}
@'
.env
.env.*
!.env.example
*.pem
*.key
*.joblib
*.pkl
*.csv
*.log
__pycache__/
.venv/
models/
reports/
data/
node_modules/
'@ | Set-Content "$lab\.gitignore" -Encoding ascii
git status --short --untracked-files=all
```

## 3. Inspect the public files in VS Code

Open the new folder in a second VS Code window with `code -n .`. Keep using the same PowerShell terminal for the commands. Inspect database connection defaults, credentials in Compose files, local paths in requirements, API keys, personal data and test fixtures. Replace private values with environment-variable references in the publishing copy. Supply a sanitized example configuration and local setup notes when needed. Never commit your real environment file. Verify that all scripts needed to regenerate synthetic data and models are present.

```powershell
git add -- windows-lab
git diff --cached --stat
git diff --cached --name-only | Where-Object { $_ -notlike 'windows-lab/*' }
git grep --cached -l -i -E 'password|secret|token|api.key|private key|postgres(ql)?://|file://|sk-[a-z0-9_-]{16,}' -- windows-lab
```

The third command must print nothing. The last command only lists possible matches. Inspect them locally, including the complete staged diff in Source Control. If an extra file is missing, copy it individually after review. To unstage a file without deleting it use `git restore --staged -- windows-lab/path/to/file`. Re-stage edited files and check the diff again.

## 4. Commit to the new branch and open a pull request

A pushed branch in a public repository is public immediately. Finish the privacy review before pushing.

```powershell
git commit -m "Add modular Windows payment investigation lab"
if ($LASTEXITCODE) { throw "Commit failed" }
git push -u origin add-windows-lab
```

Open [the comparison](https://github.com/manikanta-nitw/resolve-ai/compare/main...add-windows-lab). Choose **Create pull request**. Verify that every change is under `windows-lab/`, run the lab checks from that directory with a local configuration and review CI before merging. After merge, check the original cover, replay and Streamlit demo. The original Windows checkout is unchanged.
