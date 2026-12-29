<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Delegated work: briefs, parallel runs and questions to the owner

Read this before you write a brief for a subagent, before you start an agent or a
Workflow beside one that is running, and before you ask the owner of a project a
design question.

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
- **Say in which form the result comes back.** A short report comes back as text.
  A long one goes into a file, and the report names its path.
- **Carry corrections forward.** When an agent reports that its brief was wrong,
  for example about a path or a command, put the correction into every later
  brief for that repository.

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
