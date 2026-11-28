# HandoffGuard demo script

This walkthrough is designed for about three minutes. It approves a safe handoff, shows that approval being retrieved when a later revision contradicts it, then releases only the corrected current revision.

## Prepare before the timer

1. Start the desk with Gemini configured and `HANDOFF_AUTO_RELEASE=0`.
2. If the desk is protected, set the same `HANDOFF_REVIEW_TOKEN` in the ADK shell and enter it on the desk.
3. Set `HANDOFF_URL` to the local or Cloud Run URL.
4. Install `requirements-adk.txt` in the agent environment.
5. In terminal A, submit the safe baseline and leave the process waiting at the release gate:

```bash
export GEMINI_API_KEY='replace-me'
export GEMINI_MODEL='gemini-3.8-flash'
export HANDOFF_REVIEW_TOKEN='demo-review-token'
export HANDOFF_URL='http://127.0.0.1:8502'
python adk_demo.py
```

The command prints the desk URL and a packet ID. Save it as `BASELINE_ID`, open that packet on the desk, and keep terminal B ready for the later revisions. Start the timer once the baseline report is visible.

## Timed walkthrough

| Time | Action | Narration |
| --- | --- | --- |
| 0:00–0:20 | Show the aligned baseline and its exact evidence. | “HandoffGuard is the approval gate between agents. Nothing reaches the next agent until a current revision is approved.” |
| 0:20–0:40 | Approve the keep-alias baseline; show the implementer plan appear in terminal A. | “Approval releases revision 1 and records this reviewed decision for later handoffs.” |
| 0:40–1:15 | In terminal B run `python adk_demo.py --change --corrects BASELINE_ID`, then open the printed conflict packet. | “A later revision now says to remove the alias. It keeps the same task lineage, so the earlier approval is relevant.” |
| 1:15–1:50 | Point to the conflict quotes and **Related approved decisions**. Expand the card and show the baseline packet ID, revision, and reason; then reject the conflict. | “Gemini cites the current texts, while reviewed memory exposes the prior approved decision. The prior text never substitutes for current evidence.” |
| 1:50–2:20 | Run `python adk_demo.py --corrects CONFLICT_ID`; leave it visibly waiting and open the corrected packet. | “The rejected instruction stays held. This new child restores the keep-alias requirement, but the implementer still receives nothing until approval.” |
| 2:20–2:50 | Approve the corrected current revision and show the implementer output. | “Only the corrected current revision crosses the boundary. Superseded and rejected revisions remain unavailable.” |

If a live model call is slow, narrate the existing report while it runs and use the fallback below rather than debugging on stage.

## What to verify on screen

- Revision 1 keeps the alias, is approved, and is written to reviewed memory.
- The later remove-alias revision contains a `conflict` finding with exact quotes from the current source and handoff.
- **Related approved decisions** shows the revision 1 packet ID, revision, and one-line review reason.
- Rejecting the conflicting revision keeps its release endpoint held.
- The final keep-alias correction has the same task lineage and a higher revision.
- The implementer output appears only after the current corrected revision is approved.

## Fallbacks

No ADK environment: load **Deprecated API alias**, change the outgoing handoff to “Keep the deprecated API alias for existing clients,” submit, and approve it. Choose **Edit as new version**, change the handoff to “Remove the deprecated API alias,” submit, expand its related approval, and reject it. Edit once more to restore the keep wording, submit, and approve.

No reliable live model: use **Tools → Run Gemini demo** for the isolated two-step fixture. If the model result is unsuitable, immediately switch to **Tools → Test release flow offline**. The offline check deterministically proves approve → supersede → reject → correct → release without touching the operator queue.

No network or key: use only **Test release flow offline** and show the revision history and held releases. Be explicit that semantic retrieval is not part of this fallback.

## Do not claim

- Do not say Gemini is always correct; human approval is the default.
- Do not compare the product to another model vendor.
- Do not claim a rejected or superseded packet is delivered.
- Do not imply that shared memory bypasses review; it is written only after approval.
