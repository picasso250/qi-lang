# Friction log

- Both Bash and PowerShell tool calls were denied by the session policy ("requires approval but
  permission prompts are not available in non-interactive mode"), including the plain
  `go build -o agent.exe main.go` command. So main.go was written and reviewed by hand, but
  `agent.exe` could not be produced or locally exercised in this session.
- No compile errors were observed (no compiler run was possible). Notes from the manual review:
  - `syscall.GetFileAttributes` / `syscall.FILE_ATTRIBUTE_REPARSE_POINT` are Windows-only stdlib
    symbols; acceptable because the target is Windows x64 and the file has no build tags.
  - `os.OpenFile(..., O_CREATE|O_EXCL)` is used for write-once semantics; `errors.Is(err, os.ErrExist)`
    matches the Windows ERROR_FILE_EXISTS errno.
  - The response body cap is enforced twice: curl's `--max-filesize 1048576` and a 1 MiB writer that
    aborts oversized downloads.
