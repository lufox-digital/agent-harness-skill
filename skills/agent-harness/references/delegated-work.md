<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Delegated work: briefs, parallel runs and questions to the owner

Read this before you write a brief for a subagent, before you start an agent or a
Workflow beside one that is running, and before you ask the owner of a project a
design question.

## Contents

- [Every brief](#every-brief)
- [A brief for an agent that writes code](#a-brief-for-an-agent-that-writes-code)
- [A brief for a review or an evaluation](#a-brief-for-a-review-or-an-evaluation)
- [What an agent changes in the repository](#what-an-agent-changes-in-the-repository)
- [Waiting inside a subagent](#waiting-inside-a-subagent)
- [Agents that run in parallel](#agents-that-run-in-parallel)
- [After a usage limit ended the agents](#after-a-usage-limit-ended-the-agents)
- [Items that a running Workflow still has in its list](#items-that-a-running-workflow-still-has-in-its-list)
- [Questions to the owner of a project](#questions-to-the-owner-of-a-project)

## Every brief

- **Check what the brief asserts.** The agent follows each path, heading and command
  literally, also a wrong one. Check first what exists only on your own branch. Ask
  the agent to report every contradiction, and believe the report.
- **Give a state as a command, not as a value.** What was merged since the last tag
  changes while the agent works, so the brief holds the command that reads it.
- **For a procedure that a skill describes, name the completion check of that skill**
  as the acceptance criterion. Add no steps of your own that the skill regulates
  differently.
- **Say in which form the result comes back.** A short report comes back as text.
  A long one goes into a file, and the report names its path.

## A brief for an agent that writes code

- **Name each owning skill by its name**, for example "Load the skill
  `go-development`".
- **Take the commit form from the repository's `CONTRIBUTING.md`.** Do not state a
  form of your own. In a repository without that file, state the form that
  `git log` shows.
- **Ask for a signature and a sign-off** (`git commit -S --signoff`) in every
  brief. If the repository forbids one of them, ask for the other one only. When
  signing fails, for example without a key, the agent reports it and does not
  commit without the signature.
- **Carry corrections forward.** When an agent reports that its brief was wrong,
  for example about a path or a command, put the correction into every later
  brief for that repository.

## A brief for a review or an evaluation

- **Name the question and the limits, never the conclusion.** Add "if the premise is
  wrong, say so". When the result confirms your view without any objection, read your
  own brief again for a hint in that direction.
- **Ask what the change can remove, stop or overwrite, and whose it is.** For each
  clean-up (a `finally`, a trap, a teardown, `down -v`, `rm`), the reviewer names what
  selects the target, for example a variable with the name of a project, and what happens
  when it is empty or names something that belongs to somebody else. A reviewer who is asked about correctness only can read past it.
- **Name the commit to test, and ask for it in the result.** The reviewer makes a new
  worktree of its own at that commit and runs the code from there. The report holds the
  output of `git rev-parse HEAD` and the path of the code that each test script imported,
  because a script from an earlier round can still import an old copy. For changes that are
  not committed, name the worktree, `git diff HEAD` and each new file from
  `git status --short --untracked-files=all`, because `git diff` does not show untracked
  files.
- **Name the scratch directory, and let the agent delete its own copies at the end.** In a
  temporary directory in memory (`df -T <directory>` shows `tmpfs`) every copy of a
  repository uses memory of the whole computer: on 2026-12-31 the copies of several reviews
  held 1.1 GB. When its inodes are used up, no new file can be created there, and tools
  that need a temporary file fail.
- **Name the conditions that end the work,** for example "stop and report if somebody
  already asked for this" or "if the rules of the repository forbid it". The agent
  checks them first.
- **For a plan, the default verdict is "refuted".** Use a fresh agent and concrete
  questions: which caller breaks, on which installation is the result worse, can it
  block a request, does anything read the new value? Then check the claims of that
  agent too.
- **Split a large review by subject,** for example tests, security, language,
  documentation, conformance and CI, when the risks are independent. Merge the
  findings by severity in the main session.
- **A verifier that failed refuted nothing.** When every verifier of a finding ended
  with an error or at a rate limit, the finding is unknown and gets a new check. Log
  how many findings had no working verifier.

### A brief for a literal reader

A text that agents follow gets one reader without your context before it goes out. The
brief of that reader needs no reader of its own. Give
the reader the text, the repository and its tests, and nothing about what you meant.
Ask for these five points:

- each place where a reader who takes every word literally does the wrong thing or
  cannot go on;
- each command, compared with the script or program that it calls: does the option
  exist, is the exit code the one that the text names? The reader runs what changes
  nothing, in a scratch copy;
- each statement that another place in the repository contradicts;
- each place where a step can harm a running system or leave personal data behind;
- for each change that the reader proposes, whether a test of the repository forbids
  the new wording.

## What an agent changes in the repository

- Run `git status` after every agent, also after one that was only supposed to read.
  An edit that you did not make is suspect until you checked it. A "clean" or "done"
  from before the run is no longer valid.
- An order to design something does not stop an agent from writing files. Say in the
  brief that it writes and commits nothing, or treat the worktree as unknown
  afterwards.
- Several agents that change files in one worktree mix their changes in the commits.
  Give each one its own worktree, or let each one add only its own files by name.
  Check the final commit yourself.

## Waiting inside a subagent

A subagent whose turn has ended wakes up only for a message. In Claude Code 2.1.330 a
Bash call of more than 180 seconds moves to the background, and neither its end nor a
`Monitor` wakes the subagent (measured on 2026-11-22, anthropics/claude-code#88423).

- Tell an agent that builds, or that waits for CI or a queue, to wait in repeated
  foreground calls of at most 170 seconds each (`timeout 170 …`), and never to end
  its turn on a background notice.
- Name the handover: who gets the ticket, with which status, label and assignee.
- An agent that waits for an answer from you does the opposite. It ends its turn,
  because your message resumes it.
- When an agent ends with a text such as "waiting for the build", send it a message to
  go on. An agent that finished its work gets no message: that would start it again at
  full cost.
- Start an agent without a name when you may have to correct it. A message reaches an
  unnamed agent at its next tool call. It reaches a named one only at the end of its
  turn (73 of 73 measured cases).
- Two status messages in a row without content mean that the agent is stuck. Do the
  work yourself, and say that the independent review did not happen.

## Agents that run in parallel

- **Start about three at a time.** A larger group can meet a short-term limit of the
  server (`Server is temporarily limiting requests`), which then ends most of it. In a
  Workflow, with `tasks` as a list of functions:

  ```js
  const results = []
  for (let i = 0; i < tasks.length; i += 3)
    results.push(...await parallel(tasks.slice(i, i + 3)))
  ```

  Stop a Workflow in which every agent meets that limit. For a review or a research,
  one agent after the other is enough, and you check each result yourself.
- **Check every result.** An agent that died returns `null`. When an expensive run died
  as a whole, do the work in the main session instead of a repeat. This also holds for
  the short-term limit of the server. The usage limit of the account is the exception:
  see the next section.
- **Use a script, not agents, for a large mechanical change,** with the real check
  from the first file on.
- **Separate what they share.** Each agent that starts a server or a browser gets its
  own port and its own profile directory, both named in the brief. A directory of its
  own does not separate ports.
- **Hand out numbers in advance.** Two agents that each take the next number of a
  decision record or a migration take the same one. Give each brief its own range,
  and search the other open branches before the push. A number made from the date and
  time avoids this.
- **Hand out the targets in advance.** Each repository stands in the list of exactly
  one agent. Before an agent opens a pull request or a merge request, it lists the
  open ones of this account there. On 2026-11-26 two agents opened the same change in
  five repositories.
- **Read `args` of a Workflow defensively.** They can arrive as text:
  `const a = typeof args === "string" ? JSON.parse(args) : args`.
- **Read by its id only the output of a background command that you started.** Never
  read the output file of a subagent or the whole task directory. The file of a
  subagent is its complete transcript, and its result comes with the notice that it
  finished. To see whether an agent still runs, read the task list.

## After a usage limit ended the agents

Start a fresh agent, on another model if necessary. It reads the state from the forge
and not from memory. A pull request or a commit belongs to the interrupted work when
the progress log names its branch or its address. So let each agent write one line
into that log for every repository it finished, and keep the log outside the
temporary directory of the session. After a session limit, resume a Workflow with
`Workflow({scriptPath, resumeFromRunId})`.

## Items that a running Workflow still has in its list

A running Workflow reaches every item of its list, including the items that still
wait. If you pull a waiting item forward, the item is done twice. This holds for a
second Workflow, for an agent and for work that you do yourself.

- Let the run finish, or stop it first.
- To take an item out, stop the run, remove the item from the script and resume.
  A resume replays only the unchanged `agent()` calls before the first edited,
  new, failed or never-started one, so keep the finished calls unchanged and in
  place. Finished calls after that point run again: look them up in
  `journal.jsonl` in the transcript directory of the run, take their items out
  too, and use the results that the journal holds.

On 2026-12-24 two runs did the same two investigations for 20 minutes. That cost
1,641 extra API calls and used up the API quota of the account.

## Questions to the owner of a project

- **Build a thin end-to-end slice first** that the owner can try, and widen it
  after that.
- **Ask only what the owner can judge from a visible result.** Before you ask,
  check whether the owner can see today what each answer changes. If not, take a
  default that can be undone, say which one you took, and ask when the effect is
  visible. A choice that cannot be undone, costs money, grants access or
  publishes something needs the owner's answer first.
- **Explain in plain words**, as to a newcomer, what the thing is for and whether
  the question blocks the visible goal.
