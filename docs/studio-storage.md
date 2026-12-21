# Local studio storage

Run `uv run tools/studio_storage.py audit` at handoff and before retiring a worktree. This is a local filesystem tool. It starts no editors and makes no provider calls.

## What survives

| Event | Behaviour |
|---|---|
| Start and shutdown | The Blender session server and local Unreal supervisor check disk pressure at launch and exit. Managed Unreal checks before start and after stop. Warnings go to stderr. |
| Another render | Previous frames stay in place. The audit identifies Unreal runs and intermediate data. |
| New agent session | Reuse the private archive path from your handoff. A different checkout can have an empty projects directory. |
| Reboot | Files normally remain on disk. A stale session marker blocks cleanup. Investigate it before touching the stage. There is no boot job. |
| Worktree removal | Ignored projects, scratch and local receipts may disappear together. Archives outside the worktree survive its removal. |

Default warnings are 10 GiB of extra scratch and less than 50 GiB free. Set `STUDIO_SCRATCH_GIB` and `STUDIO_FREE_GIB` to change them. Set `STUDIO_STORAGE_AUDIT=0` to silence the session hooks. Audit counts each inode once across projects and scratch, assigning shared files to projects first. Stage rows are standalone estimates. Copy-on-write sharing, sparse files and filesystem snapshots affect actual free space. Warnings do not stop work. The hooks do not hash, archive or remove files.

## Check a Remotion bundle before clearing it

A bundle can hold an earlier take after the project has moved on. We checked ten bundles.
In nine, every file under `out/bundle/public/` matched the current file at the same path
under `public/`. In the tenth, three files were missing from those paths under `public/`
and four had different contents. We kept that bundle.

If your project copies `public/` to `out/bundle/public/`, stop any processes writing to
these trees. From the project directory on macOS or Linux, check that `out`, `out/bundle`,
`out/bundle/public` and `public` are directories. Stop if any is a symbolic link.
Check both trees for links and other special files.

```sh
find out/bundle/public public ! -type f ! -type d -print
```

If this prints any paths or reports an error, keep the bundle for review. Otherwise
compare the two trees.

```sh
diff -qr out/bundle/public public
```

Look for **both an exit status of 0 and no output** before calling the trees a match.
In a macOS test, `diff` printed a difference but returned 0 when a file on one side
was a directory on the other. We saw this in both directions.

Read every difference, including when `diff` exits with 1. Keep the bundle for review
unless every difference is an extra entry on the current project side (`public/`).
An exit status above 1 or any error means the comparison failed. Keep the bundle.

This checks the copied assets alone. Check the rest of the bundle for work you still need,
including the exact build used for a render. Get approval before removing anything.

## Save a private version

Stop writers first. Choose a trusted checkout. The default destination is `~/VideoStudio/archives`. Keep that directory private. The contents can include local configuration, scripts and billing records. Never commit or upload the whole archive.

```sh
uv run tools/studio_storage.py archive
# Set A to the returned archive directory, including its digest.
uv run tools/studio_storage.py verify "$A"
uv run tools/studio_storage.py restore "$A" /path/to/a/new/private/project
```

The archive holds a readable tree and an inventory. It checks every copy against the source before installation. The directory name is the SHA256 of the inventory. Keep that ID in independent private records. Repeating the same inputs reuses the same verified version. Different inputs produce separate versions. There is no automatic expiration of archives.

On macOS this uses filesystem clones. A later write to either file leaves the other intact. If cloning is unavailable, check free space before requesting `--full-copy`. Other platforms use ordinary copies. A clone on the same disk protects against worktree loss only. Keep an independent backup on a second device for disk failure. Plan for full temporary space on a copying filesystem.

The default project is `projects/unreal-studio`. Its archive also covers the managed Unreal lease directory, legacy ledger, stage store and managed stage inputs under scratch. It excludes stage Saved, Intermediate, DerivedDataCache and session locks. Move accepted frames and any unique material you want to keep into the production project before archiving. On POSIX and Windows the archive holds existing stage locks during copying. It reports stages without locks and pending saves. An interrupted save is forensic evidence only. Recover from the last verified snapshot. Use `archive --project NAME` for another private production folder such as a Blender project. Only that project folder is included.

Restore creates a new production folder. Review the archived scratch records separately. Never revive stale sessions or blindly replace a newer ledger. Before any new spending, reconcile live provider state and restore the correct private budget history. For editable takes use the [Unreal snapshot procedure](unreal/discoveries/portable-replay.md).

## Review retention

```sh
uv run tools/studio_storage.py duplicates "$A"
uv run tools/studio_storage.py cleanup "$A" --dry-run
```

These commands check only numbered PNG and EXR queue frames in managed Unreal run and job directories on POSIX. They match bytes against the archived production project. A private copy under archived scratch alone is insufficient. Duplicates includes recent matches. The cleanup plan only includes matches at least seven days old by modification time. Increase the window with `--days`. After 14 days the audit flags older stages for manual review based on directory and sidecar timestamps. This is a hint, never permission to remove a stage.

Keep source assets, accepted movies, snapshots, receipts, decisions and selected comparisons. Keep a frame directory when tools still need its original paths. Place a `.keep` marker in the stage, run or job to protect it. The tool cannot infer creative intent or every external dependency. It skips linked frames, pending jobs, busy stages and incomplete saves. It never prunes Blender data, unique frames, intermediate directories or whole stages.

Review the exact plan including every source path and recovery path. Save that plan privately. **Only after explicit approval** of the plan, run `uv run tools/studio_storage.py cleanup "$A" --approve REVIEWED_SHA256` with the same retention window. This permanently unlinks the listed scratch copies. It regenerates the plan from disk, takes studio locks and rechecks files. Use an idle trusted filesystem and keep other writers out. A change can interrupt cleanup after some files have been removed. Audit again after interruption. To recover a frame, copy its recorded archive counterpart to the missing path and verify the recorded hash.
