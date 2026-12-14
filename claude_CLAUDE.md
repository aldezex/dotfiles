# Global instructions

## MANDATORY: do not leave junk behind

Álvaro's rule (2026-07-28, after running out of disk: 266 abandoned clones of a
single repo in `/private/tmp` taking up 268 GB, and not one agent picked them
up).

**Anything you generate outside the repo is yours, and you collect it before you
finish.** That includes:

- **Clones and temporary copies** in the system temp directory — `$TMPDIR`,
  `/tmp` and `/private/tmp` on macOS; `/tmp` on Linux and WSL — or in any
  scratch area. If you `git clone` or `cp -r` the project to try something,
  delete it when you are done.
- **Git worktrees.** If you create one, remove it with `git worktree remove`
  when you finish. Check with `git worktree list` that you left none behind.
- **Build artifacts inside those copies**: `node_modules`, `target`, `.next`,
  `dist`, `build`, `__pycache__`, `.venv`. In a temporary copy those run
  1-2 GB each.
- **Docker containers, images and volumes** created for a one-off test.

### How to do it right

1. **Work inside the project whenever you can.** A worktree under
   `.claude/worktrees/` beats a loose clone in `/tmp`: it shows up in
   `git worktree list` instead of getting lost.
2. **If you need scratch space, use the session scratchpad directory**, not
   `/private/tmp` directly. The harness isolates and labels it.
3. Before finishing, check only the resources you created in this session.
   Keep locked or active worktrees, uncommitted changes, ignored files and
   unique commits. If ownership or safety is uncertain, report what remains.
4. Remove a disposable worktree with `git worktree remove` without force.
   Leave Codex-managed worktrees to their registered owner. Never sweep shared
   temporary directories or unlock worktrees for cleanup.
